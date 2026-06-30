
"""FraudShield configuration."""

import os
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
MODELS_DIR = PROJECT_ROOT / "models"

TRAIN_DATA_PATH = DATA_DIR / "fraudTrain.csv"
TEST_DATA_PATH = DATA_DIR / "fraudTest.csv"

PAYSIM_DATA_PATH = DATA_DIR / "paysim.csv"
PAYSIM_TRAIN_DATA_PATH = DATA_DIR / "paysim_train.csv"
PAYSIM_TEST_DATA_PATH = DATA_DIR / "paysim_test.csv"
PAYSIM_SAMPLE_DATA_PATH = DATA_DIR / "paysim_sample.csv"
PAYSIM_STEP_COLUMN = "step"
PAYSIM_TARGET_COLUMN = "isFraud"
PAYSIM_DEFAULT_TRAIN_FRACTION = 0.80
PAYSIM_DEFAULT_SAMPLE_SIZE = 50_000
PAYSIM_DEFAULT_CHUNK_SIZE = 50_000

MODEL_PATH = MODELS_DIR / "fraud_xgb_model.joblib"
FEATURE_COLUMNS_PATH = MODELS_DIR / "feature_columns.joblib"
TRAINING_MEDIAN_PATH = MODELS_DIR / "training_amount_median.joblib"
METADATA_PATH = MODELS_DIR / "model_metadata.joblib"

MODEL_NAME = "credit_card_xgboost"
MODEL_VERSION = "v1"
TRAINED_ON = "fraudTrain.csv"

THRESHOLD_CANDIDATES = [0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60]
DEFAULT_FRAUD_THRESHOLD = 0.35

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
KAFKA_TOPIC_RAW = "transactions.raw"
KAFKA_TOPIC_SCORED = "transactions.scored"
KAFKA_TOPIC_ALERTS = "fraud.alerts"
KAFKA_TOPIC_DEAD_LETTER = "fraud.dead-letter"
KAFKA_TRANSACTION_SOURCE = "credit_card"
KAFKA_PAYSIM_SOURCE = "paysim"
KAFKA_CONSUMER_GROUP_FLINK = "fraudshield-flink"
KAFKA_CONSUMER_GROUP_PERSISTENCE = "fraudshield-persistence"

PAYSIM_MODEL_NAME = "paysim_rules"
PAYSIM_MODEL_VERSION = "v1"
PAYSIM_EPOCH_START = datetime(2019, 1, 1, tzinfo=timezone.utc)
PAYSIM_RULE_THRESHOLD = float(os.getenv("PAYSIM_RULE_THRESHOLD", "0.5"))
PAYSIM_VELOCITY_LIMIT_1H = int(os.getenv("PAYSIM_VELOCITY_LIMIT_1H", "5"))
PAYSIM_LARGE_AMOUNT = float(os.getenv("PAYSIM_LARGE_AMOUNT", "200000"))
PAYSIM_HIGH_RISK_TYPES = {"TRANSFER", "CASH_OUT"}

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://fraudshield:fraudshield@localhost:5432/fraudshield",
)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6380/0")
REDIS_RECENT_TRANSACTIONS_LIMIT = int(os.getenv("REDIS_RECENT_TRANSACTIONS_LIMIT", "20"))
REDIS_RECENT_ALERTS_LIMIT = int(os.getenv("REDIS_RECENT_ALERTS_LIMIT", "50"))

FLINK_VELOCITY_LIMIT_5M = int(os.getenv("FLINK_VELOCITY_LIMIT_5M", "5"))
FLINK_LARGE_AMOUNT_USD = float(os.getenv("FLINK_LARGE_AMOUNT_USD", "500"))
FLINK_LONG_DISTANCE_KM = float(os.getenv("FLINK_LONG_DISTANCE_KM", "500"))
FLINK_AMOUNT_DEVIATION_USD = float(os.getenv("FLINK_AMOUNT_DEVIATION_USD", "200"))

FASTAPI_URL = os.getenv("FASTAPI_URL", "http://localhost:8001")
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))

TARGET_COLUMN = "is_fraud"
TIMESTAMP_COLUMN = "trans_date_trans_time"
CARD_COLUMN = "cc_num"
AMOUNT_COLUMN = "amt"

CATEGORICAL_COLUMNS = ["category", "gender", "state"]

# Columns excluded from model training. Some are identifiers, raw helper columns,
# high-cardinality text columns, or raw date fields already represented by features.
DROP_COLUMNS = [
    TARGET_COLUMN,
    CARD_COLUMN,
    "first",
    "last",
    "street",
    "trans_num",
    TIMESTAMP_COLUMN,
    "dob",
    "prev_time",
    "prior_total_amt",
    "merchant",
    "city",
    "job",
    "zip",
]

DEFAULT_VALIDATION_FRACTION = 0.20
RANDOM_STATE = 42
