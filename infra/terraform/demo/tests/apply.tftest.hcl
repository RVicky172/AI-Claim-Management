# Runs a complete apply and destroy against the stand-in: the password must find its way from the secret to the user.

mock_provider "google" {
  source = "./tests/mocks"

  mock_ephemeral "google_secret_manager_secret_version" {
    defaults = {
      secret_data = "postgresql+asyncpg://claims:abc123@/claims?host=/cloudsql/test"
    }
  }
  mock_resource "google_managed_kafka_cluster" {
    defaults = { bootstrap_address = "bootstrap.example.com" } # like the real one: without a port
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

run "up" {
  assert {
    condition     = length(google_sql_user.service) == 2
    error_message = "Both users exist after up."
  }

  assert {
    condition     = output.kafka_bootstrap == "bootstrap.example.com:9092"
    error_message = "Services need the port in KAFKA_BOOTSTRAP."
  }
}
