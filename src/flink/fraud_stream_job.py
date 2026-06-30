
"""Flink streaming fraud detection job."""

from __future__ import annotations

import json
import os
from typing import Iterable

from pyflink.common.serialization import SimpleStringSchema
from pyflink.common.typeinfo import Types
from pyflink.common.watermark_strategy import WatermarkStrategy
from pyflink.datastream import KeyedProcessFunction, RuntimeContext, StreamExecutionEnvironment
from pyflink.datastream.connectors.kafka import (
    KafkaOffsetsInitializer,
    KafkaRecordSerializationSchema,
    KafkaSink,
    KafkaSource,
)
from pyflink.datastream.functions import MapFunction
from pyflink.datastream.state import ValueStateDescriptor

from src.config import (
    KAFKA_BOOTSTRAP_SERVERS,
    KAFKA_CONSUMER_GROUP_FLINK,
    KAFKA_TOPIC_ALERTS,
    KAFKA_TOPIC_DEAD_LETTER,
    KAFKA_TOPIC_RAW,
    KAFKA_TOPIC_SCORED,
    PAYSIM_MODEL_NAME,
    PAYSIM_MODEL_VERSION,
)
from src.flink.feature_state import (
    compute_streaming_features,
    event_to_transaction,
    history_to_transactions,
)
from src.flink.rules import evaluate_reason_codes
from src.flink.schemas import build_dead_letter_record, parse_event
from src.flink.scoring import build_scored_event, load_model_version


class EventValidationMapper(MapFunction):
    """Split valid events from dead-letter payloads."""

    def map(self, value: str) -> str:
        try:
            event = parse_event(value)
            return json.dumps({"type": "valid", "event": event})
        except Exception as exc:
            return json.dumps(
                {
                    "type": "invalid",
                    "payload": build_dead_letter_record(value, exc),
                }
            )


class FraudProcessFunction(KeyedProcessFunction):
    """Stateful per-customer fraud scoring for credit-card and PaySim sources."""

    def open(self, runtime_context: RuntimeContext) -> None:
        from src.inference import FraudScorer

        self.scorer = FraudScorer()
        self.credit_card_model_version = load_model_version()
        self.paysim_model_version = f"{PAYSIM_MODEL_NAME}-{PAYSIM_MODEL_VERSION}"
        history_descriptor = ValueStateDescriptor("card_history_json", Types.STRING())
        self.history_state = runtime_context.get_state(history_descriptor)

    def _read_history(self) -> list[dict]:
        raw = self.history_state.value()
        if not raw:
            return []
        return json.loads(raw)

    def _write_history(self, history: list[dict]) -> None:
        self.history_state.update(json.dumps(history[-100:]))

    def _score_credit_card(self, event: dict, history_events: list[dict]) -> str:
        history_transactions = history_to_transactions(history_events)
        transaction = event_to_transaction(event)

        prediction = self.scorer.score(transaction, card_history=history_transactions)
        streaming_features = compute_streaming_features(event, history_events)
        reason_codes = evaluate_reason_codes(event, streaming_features, prediction)
        return build_scored_event(
            event=event,
            prediction=prediction,
            reason_codes=reason_codes,
            streaming_features=streaming_features,
            model_version=self.credit_card_model_version,
        )

    def _score_paysim(self, event: dict, history_events: list[dict]) -> str:
        from src.paysim.feature_state import compute_streaming_features as compute_paysim_features
        from src.paysim.rules import evaluate_reason_codes as evaluate_paysim_reason_codes
        from src.paysim.rules import score_from_reason_codes

        streaming_features = compute_paysim_features(event, history_events)
        reason_codes = evaluate_paysim_reason_codes(event, streaming_features)
        prediction = score_from_reason_codes(reason_codes)
        return build_scored_event(
            event=event,
            prediction=prediction,
            reason_codes=reason_codes,
            streaming_features=streaming_features,
            model_version=self.paysim_model_version,
        )

    def process_element(self, value: str, ctx: KeyedProcessFunction.Context) -> Iterable[str]:
        event = json.loads(value)
        history_events = self._read_history()

        if event.get("source") == "paysim":
            scored_payload = self._score_paysim(event, history_events)
        else:
            scored_payload = self._score_credit_card(event, history_events)

        history_events.append(event)
        self._write_history(history_events)
        yield scored_payload


def build_execution_environment() -> StreamExecutionEnvironment:
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_parallelism(int(os.getenv("FLINK_PARALLELISM", "1")))
    env.enable_checkpointing(int(os.getenv("FLINK_CHECKPOINT_INTERVAL_MS", "60000")))

    connector_jar = os.getenv(
        "FLINK_KAFKA_CONNECTOR_JAR",
        "/opt/flink/lib/flink-connector-kafka-3.2.0-1.18.jar",
    )
    if os.path.exists(connector_jar):
        env.add_jars(f"file://{connector_jar}")

    return env


def build_kafka_source(bootstrap_servers: str) -> KafkaSource:
    return (
        KafkaSource.builder()
        .set_bootstrap_servers(bootstrap_servers)
        .set_topics(KAFKA_TOPIC_RAW)
        .set_group_id(KAFKA_CONSUMER_GROUP_FLINK)
        .set_starting_offsets(KafkaOffsetsInitializer.earliest())
        .set_value_only_deserializer(SimpleStringSchema())
        .build()
    )


def build_kafka_sink(topic: str, bootstrap_servers: str) -> KafkaSink:
    return (
        KafkaSink.builder()
        .set_bootstrap_servers(bootstrap_servers)
        .set_record_serializer(
            KafkaRecordSerializationSchema.builder()
            .set_topic(topic)
            .set_value_serialization_schema(SimpleStringSchema())
            .build()
        )
        .build()
    )


def build_pipeline(env: StreamExecutionEnvironment, bootstrap_servers: str) -> None:
    raw_stream = env.from_source(
        build_kafka_source(bootstrap_servers),
        WatermarkStrategy.no_watermarks(),
        "transactions-raw-source",
    )

    validated = raw_stream.map(
        EventValidationMapper(),
        output_type=Types.STRING(),
    )

    dead_letter_stream = validated.filter(
        lambda message: json.loads(message)["type"] == "invalid"
    ).map(lambda message: json.loads(message)["payload"])

    valid_events = validated.filter(
        lambda message: json.loads(message)["type"] == "valid"
    ).map(lambda message: json.dumps(json.loads(message)["event"]))

    scored_stream = valid_events.key_by(
        lambda message: json.loads(message)["customer_id"]
    ).process(FraudProcessFunction(), output_type=Types.STRING())

    alert_stream = scored_stream.filter(
        lambda message: json.loads(message)["fraud_prediction"] is True
    )

    scored_stream.sink_to(build_kafka_sink(KAFKA_TOPIC_SCORED, bootstrap_servers))
    alert_stream.sink_to(build_kafka_sink(KAFKA_TOPIC_ALERTS, bootstrap_servers))
    dead_letter_stream.sink_to(
        build_kafka_sink(KAFKA_TOPIC_DEAD_LETTER, bootstrap_servers)
    )


def main() -> None:
    bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", KAFKA_BOOTSTRAP_SERVERS)
    env = build_execution_environment()
    build_pipeline(env, bootstrap_servers)
    env.execute("fraudshield-stream-job")


if __name__ == "__main__":
    main()
