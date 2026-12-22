# data-uploader and its PostgreSQL: two containers on one virtual machine. LLD 4.9, 4.10 and 4.16.
#
# It reads Kafka, so the machine exists only together with it. It has no public address: it reaches Google's services
# through the private access of its subnet, and nothing else on the internet.

resource "google_compute_subnetwork" "data_uploader" {
  name                     = "data-uploader"
  network                  = "default"
  region                   = var.region
  ip_cidr_range            = "10.20.0.0/28" # outside 10.128.0.0/9, which the default network uses
  private_ip_google_access = true
}

# Fixed, so that the machine can be recognised. Kafka does not ask for it: it checks the identity.
resource "google_compute_address" "data_uploader" {
  name         = "data-uploader"
  region       = var.region
  address_type = "INTERNAL"
  address      = "10.20.0.10"
  subnetwork   = google_compute_subnetwork.data_uploader.id
}

# Apart from the machine, because up replaces the machine for a new image, and the database must survive that.
resource "google_compute_disk" "data_uploader" {
  count = var.kafka ? 1 : 0
  name  = "data-uploader-database"
  zone  = "${var.region}-a"
  type  = "pd-balanced"
  size  = 10
}

resource "google_compute_instance" "data_uploader" {
  count                     = var.kafka ? 1 : 0
  name                      = "data-uploader-vm"
  zone                      = "${var.region}-a"
  machine_type              = "e2-small"
  allow_stopping_for_update = true
  deletion_protection       = false

  boot_disk {
    initialize_params {
      image = "cos-cloud/cos-stable" # Google's system for containers
      size  = 10
      type  = "pd-balanced"
    }
  }

  attached_disk {
    source      = google_compute_disk.data_uploader[0].id
    device_name = "database"
  }

  # Without a block access_config there is no public address.
  network_interface {
    subnetwork = google_compute_subnetwork.data_uploader.id
    network_ip = google_compute_address.data_uploader.address
  }

  service_account {
    email  = "sa-data-uploader@${var.project_id}.iam.gserviceaccount.com"
    scopes = ["cloud-platform"] # the roles of the identity decide, LLD 4.10
  }

  shielded_instance_config {
    enable_secure_boot = true
  }

  metadata = {
    enable-oslogin         = "TRUE"
    block-project-ssh-keys = "TRUE"
    google-logging-enabled = "true" # sends what the containers print to Cloud Logging
  }

  # A change here, such as a new image, replaces the machine. The key startup-script would wait for a restart.
  metadata_startup_script = templatefile("${path.module}/data-uploader.sh.tftpl", {
    image    = local.images["data-uploader"]
    registry = "${var.region}-docker.pkg.dev"
    settings = {
      GOOGLE_CLOUD_PROJECT     = var.project_id
      GCP_PROJECT              = var.project_id
      KAFKA_BOOTSTRAP          = local.worker_settings["KAFKA_BOOTSTRAP"]
      KAFKA_AUTH               = "google"
      AI_PRE_ADJUDICATION_URL  = local.url["ai-pre-adjudication"]
      AI_PRE_ADJUDICATION_AUTH = "google"
      SOURCE_BUCKET            = google_storage_bucket.documents.name
      DOCUMENTS_BUCKET         = google_storage_bucket.copies.name
      BIGQUERY_DATASET         = "pre_adjudication"
    }
  })

  depends_on = [
    google_managed_kafka_topic.claims, google_cloud_run_v2_service_iam_member.caller,
    google_storage_bucket_iam_member.documents, google_storage_bucket_iam_member.copies,
  ]
}
