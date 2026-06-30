data "google_client_config" "current" {}

resource "google_project_service" "required" {
  for_each = toset([
    "compute.googleapis.com",
    "storage.googleapis.com",
    "iam.googleapis.com",
  ])

  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

resource "google_storage_bucket" "artifacts" {
  name                        = coalesce(var.bucket_name, "${var.name_prefix}-artifacts-${data.google_client_config.current.project}")
  location                    = var.region
  uniform_bucket_level_access = true
  force_destroy               = true

  depends_on = [google_project_service.required]
}

resource "google_service_account" "vm" {
  account_id   = "${var.name_prefix}-vm"
  display_name = "FraudShield VM service account"

  depends_on = [google_project_service.required]
}

resource "google_storage_bucket_iam_member" "vm_reader" {
  bucket = google_storage_bucket.artifacts.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.vm.email}"
}

resource "google_compute_firewall" "admin_access" {
  name    = "${var.name_prefix}-admin-access"
  network = "default"

  direction = "INGRESS"
  priority  = 1000

  source_ranges = [var.admin_cidr]

  allow {
    protocol = "tcp"
    ports    = ["22", "8001", "8501", "8080", "8081"]
  }

  target_tags = [var.name_prefix]

  depends_on = [google_project_service.required]
}

resource "google_compute_instance" "app" {
  name         = "${var.name_prefix}-app"
  machine_type = var.machine_type
  zone         = var.zone

  tags = [var.name_prefix]

  boot_disk {
    initialize_params {
      image = "ubuntu-os-cloud/ubuntu-2204-lts"
      size  = var.disk_size_gb
      type  = "pd-balanced"
    }
  }

  network_interface {
    network = "default"
    access_config {}
  }

  service_account {
    email  = google_service_account.vm.email
    scopes = ["cloud-platform"]
  }

  metadata = {
    enable-oslogin = "TRUE"
  }

  metadata_startup_script = templatefile("${path.module}/startup.sh.tpl", {
    bucket_name      = google_storage_bucket.artifacts.name
    repo_url         = var.repo_url
    repo_branch      = var.repo_branch
    auto_start_stack = var.auto_start_stack
  })

  depends_on = [
    google_project_service.required,
    google_storage_bucket_iam_member.vm_reader,
    google_compute_firewall.admin_access,
  ]
}
