# The virtual machine of data-uploader against LLD 4.9, 4.10 and 4.16.

mock_provider "google" {
  source = "./tests/mocks"

  mock_data "google_project" {
    defaults = { number = "123456789" }
  }
  override_resource {
    target          = google_managed_kafka_cluster.claims
    override_during = plan
    values          = { bootstrap_address = "bootstrap.example.com" }
  }
}
mock_provider "random" {}

override_data {
  target = data.terraform_remote_state.base
  values = { outputs = { firebase_api_key = "public-key", firebase_project_id = "test-project" } }
}

variables {
  project_id = "test-project"
}

run "machine" {
  command = plan

  assert {
    condition = (
      google_compute_instance.data_uploader[0].name == "data-uploader-vm" &&
      google_compute_instance.data_uploader[0].machine_type == "e2-small" &&
      google_compute_instance.data_uploader[0].zone == "us-central1-a" &&
      google_compute_instance.data_uploader[0].boot_disk[0].initialize_params[0].image == "cos-cloud/cos-stable" &&
      !google_compute_instance.data_uploader[0].deletion_protection
    )
    error_message = "One small machine, which down may delete."
  }

  assert {
    condition = (
      google_compute_instance.data_uploader[0].network_interface[0].network_ip == "10.20.0.10" &&
      google_compute_address.data_uploader.address == "10.20.0.10" &&
      google_compute_address.data_uploader.address_type == "INTERNAL"
    )
    error_message = "A fixed internal address."
  }

  assert {
    condition = (
      length(google_compute_instance.data_uploader[0].network_interface) == 1 &&
      length(google_compute_instance.data_uploader[0].network_interface[0].access_config) == 0 &&
      length(google_compute_instance.data_uploader[0].network_interface[0].ipv6_access_config) == 0 &&
      google_compute_subnetwork.data_uploader.private_ip_google_access
    )
    error_message = "No public address; Google's services are reached privately."
  }

  assert {
    condition = (
      google_compute_instance.data_uploader[0].service_account[0].email ==
      "sa-data-uploader@test-project.iam.gserviceaccount.com"
    )
    error_message = "Its own identity, not the default one."
  }

  assert {
    condition = (
      google_compute_disk.data_uploader[0].size == 10 &&
      google_compute_instance.data_uploader[0].attached_disk[0].device_name == "database"
    )
    error_message = "The database is on its own disk, under the name that the script expects."
  }
}

run "script" {
  command = plan

  assert {
    condition = toset(regexall("--env ([^ ]+)", google_compute_instance.data_uploader[0].metadata_startup_script)[*][0]) == toset([
      "GOOGLE_CLOUD_PROJECT=test-project",
      "GCP_PROJECT=test-project",
      "KAFKA_BOOTSTRAP=bootstrap.example.com:9092",
      "KAFKA_AUTH=google",
      "AI_PRE_ADJUDICATION_URL=https://ai-pre-adjudication-123456789.us-central1.run.app",
      "AI_PRE_ADJUDICATION_AUTH=google",
      "SOURCE_BUCKET=test-project-claims-documents",
      "DOCUMENTS_BUCKET=test-project-data-uploader-documents",
      "BIGQUERY_DATASET=pre_adjudication",
    ])
    error_message = "Settings of LLD 4.16; no setting of an emulator and no password."
  }

  assert {
    condition = (
      length(regexall("us-central1-docker.pkg.dev/test-project/claims/data-uploader@sha256:abc", google_compute_instance.data_uploader[0].metadata_startup_script)) == 3 &&
      !strcontains(google_compute_instance.data_uploader[0].metadata_startup_script, "\r")
    )
    error_message = "One image, by its digest, is fetched, brings the database up to date and runs. Linux line ends."
  }

  assert {
    condition     = !strcontains(google_compute_instance.data_uploader[0].metadata_startup_script, "--publish")
    error_message = "No container opens a port to the network."
  }
}

run "without_kafka" {
  command = plan
  variables {
    kafka = false
  }

  assert {
    condition     = length(google_compute_instance.data_uploader) == 0 && length(google_compute_disk.data_uploader) == 0
    error_message = "Without Kafka there is no machine and no disk to pay for."
  }
}
