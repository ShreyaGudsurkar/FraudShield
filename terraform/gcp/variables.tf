variable "project_id" {
  description = "GCP project ID."
  type        = string
}

variable "region" {
  description = "GCP region for the artifact bucket."
  type        = string
  default     = "us-central1"
}

variable "zone" {
  description = "GCP zone for the Compute Engine VM."
  type        = string
  default     = "us-central1-a"
}

variable "name_prefix" {
  description = "Prefix for resource names."
  type        = string
  default     = "fraudshield"
}

variable "machine_type" {
  description = "Compute Engine machine type (Kafka + Flink need RAM)."
  type        = string
  default     = "e2-standard-4"
}

variable "disk_size_gb" {
  description = "Boot disk size in GB."
  type        = number
  default     = 80
}

variable "admin_cidr" {
  description = "CIDR allowed to reach dashboard/API ports (use YOUR_IP/32)."
  type        = string
}

variable "repo_url" {
  description = "Optional Git URL cloned on first boot. Leave empty to sync code manually."
  type        = string
  default     = ""
}

variable "repo_branch" {
  description = "Git branch to clone when repo_url is set."
  type        = string
  default     = "main"
}

variable "auto_start_stack" {
  description = "Run docker compose on VM startup after clone/sync prerequisites."
  type        = bool
  default     = false
}

variable "bucket_name" {
  description = "Optional fixed GCS bucket name. Leave empty to generate one."
  type        = string
  default     = ""
}
