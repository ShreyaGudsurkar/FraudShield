output "project_id" {
  value = var.project_id
}

output "vm_name" {
  value = google_compute_instance.app.name
}

output "vm_zone" {
  value = var.zone
}

output "vm_external_ip" {
  value = google_compute_instance.app.network_interface[0].access_config[0].nat_ip
}

output "gcs_artifacts_bucket" {
  value = google_storage_bucket.artifacts.name
}

output "ssh_command" {
  value = "gcloud compute ssh ${google_compute_instance.app.name} --zone=${var.zone} --project=${var.project_id}"
}

output "dashboard_url" {
  value = "http://${google_compute_instance.app.network_interface[0].access_config[0].nat_ip}:8501"
}

output "api_url" {
  value = "http://${google_compute_instance.app.network_interface[0].access_config[0].nat_ip}:8001"
}

output "flink_ui_url" {
  value = "http://${google_compute_instance.app.network_interface[0].access_config[0].nat_ip}:8081"
}

output "destroy_command" {
  value = "cd terraform/gcp && terraform destroy"
}
