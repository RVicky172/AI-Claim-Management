# Runs a complete apply and destroy against the stand-in: the password must find its way from the secret to the user.

mock_provider "google" {
  mock_ephemeral "google_secret_manager_secret_version" {
    defaults = {
      secret_data = "postgresql+asyncpg://claims:abc123@/claims?host=/cloudsql/test"
    }
  }
}
mock_provider "random" {}

variables {
  project_id = "test-project"
}

run "up" {
  assert {
    condition     = length(google_sql_user.service) == 2
    error_message = "Both users exist after up."
  }
}
