# Fast tests without a Google account: the provider is a stand-in.

mock_provider "google" {
  mock_data "google_project" {
    defaults = { number = "123456789" }
  }
}

variables {
  project_id           = "test-project"
  github_repository_id = "1111"
  github_owner_id      = "2222"
}

run "identities" {
  command = plan

  assert {
    condition = toset([for account in google_service_account.service : account.account_id]) == toset([
      "sa-web", "sa-claims-api", "sa-claims-worker", "sa-adjudicator", "sa-ai-pre-adjudication",
      "sa-data-uploader",
    ])
    error_message = "One identity per service, as in LLD 4.10."
  }

  assert {
    condition = toset(keys(google_project_iam_member.service)) == toset([
      "claims-api roles/cloudsql.client",
      "claims-worker roles/cloudsql.client",
      "claims-worker roles/managedkafka.client",
      "adjudicator roles/cloudsql.client",
      "adjudicator roles/managedkafka.client",
      "ai-pre-adjudication roles/aiplatform.user",
      "data-uploader roles/managedkafka.client",
      "data-uploader roles/logging.logWriter",
    ])
    error_message = "Exactly the project roles of LLD 4.10."
  }

  assert {
    condition     = alltrue([for key, grant in google_project_iam_member.service : endswith(key, " ${grant.role}")])
    error_message = "The key names the role that is given."
  }

  assert {
    condition     = google_service_account_iam_member.claims_api_signs_urls.role == "roles/iam.serviceAccountTokenCreator"
    error_message = "claims-api may sign with its own identity."
  }
}

run "images" {
  command = plan

  assert {
    condition = (
      google_artifact_registry_repository.claims.format == "DOCKER" &&
      google_artifact_registry_repository.claims.location == "us-central1"
    )
    error_message = "One Docker image store in us-central1."
  }

  assert {
    condition     = google_artifact_registry_repository_iam_member.data_uploader_fetches_images.role == "roles/artifactregistry.reader"
    error_message = "The virtual machine fetches images with its own identity, and stores none."
  }
}

run "sign_in" {
  command = plan

  assert {
    condition     = google_identity_platform_config.sign_in.sign_in[0].email[0].enabled
    error_message = "Sign-in with email and password is on."
  }

  assert {
    condition     = try(google_identity_platform_config.sign_in.sign_in[0].phone_number[0].enabled, null) == false
    error_message = "Sign-in by phone is off, and the code says so: otherwise every run reports a change."
  }

  assert {
    condition     = google_identity_platform_config.sign_in.client[0].permissions[0].disabled_user_signup
    error_message = "Nobody creates an account on their own."
  }

  assert {
    condition = toset(google_identity_platform_config.sign_in.authorized_domains) == toset([
      "web-123456789.us-central1.run.app"
    ])
    error_message = "Only the web service's address."
  }
}
