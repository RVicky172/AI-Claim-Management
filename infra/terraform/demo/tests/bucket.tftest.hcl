mock_provider "google" {
  source = "./tests/mocks"

  mock_data "google_project" {
    defaults = { number = "123456789" }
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

run "bucket" {
  command = plan

  assert {
    condition = (
      google_storage_bucket.documents.name == "test-project-claims-documents" &&
      google_storage_bucket.documents.location == "US-CENTRAL1" &&
      google_storage_bucket.documents.uniform_bucket_level_access &&
      google_storage_bucket.documents.public_access_prevention == "enforced"
    )
    error_message = "Private bucket of LLD 4.13."
  }

  assert {
    condition = (
      google_storage_bucket.documents.cors[0].origin == tolist(["https://web-123456789.us-central1.run.app"]) &&
      toset(google_storage_bucket.documents.cors[0].method) == toset(["GET", "PUT"]) &&
      toset(google_storage_bucket.documents.cors[0].response_header) == toset([
        "Content-Type", "x-goog-content-length-range", "x-goog-if-generation-match"
      ])
    )
    error_message = "Browsers upload only from the web service, with the three signed headers."
  }

  assert {
    condition = (
      one(google_storage_bucket.documents.lifecycle_rule[0].action).type == "Delete" &&
      one(google_storage_bucket.documents.lifecycle_rule[0].condition).age == 30
    )
    error_message = "Files are deleted after 30 days."
  }

  assert {
    condition = (
      google_storage_bucket.documents.force_destroy &&
      google_storage_bucket.documents.soft_delete_policy[0].retention_duration_seconds == 0
    )
    error_message = "Down deletes the bucket with its files and keeps no hidden copy."
  }

  assert {
    condition = toset([for r in google_storage_bucket_iam_member.documents : "${r.role} ${r.member}"]) == toset([
      "roles/storage.objectCreator serviceAccount:sa-claims-api@test-project.iam.gserviceaccount.com",
      "roles/storage.objectViewer serviceAccount:sa-claims-api@test-project.iam.gserviceaccount.com",
      "roles/storage.objectViewer serviceAccount:sa-data-uploader@test-project.iam.gserviceaccount.com",
    ])
    error_message = "claims-api creates and reads, data-uploader reads, nobody else."
  }
}

run "copies" {
  command = plan

  assert {
    condition = (
      google_storage_bucket.copies.name == "test-project-data-uploader-documents" &&
      google_storage_bucket.copies.location == "US-CENTRAL1" &&
      google_storage_bucket.copies.uniform_bucket_level_access &&
      google_storage_bucket.copies.public_access_prevention == "enforced" &&
      length(google_storage_bucket.copies.cors) == 0
    )
    error_message = "Private bucket of LLD 4.13, closed to browsers."
  }

  assert {
    condition = (
      one(google_storage_bucket.copies.lifecycle_rule[0].action).type == "Delete" &&
      one(google_storage_bucket.copies.lifecycle_rule[0].condition).age == 30 &&
      google_storage_bucket.copies.force_destroy &&
      google_storage_bucket.copies.soft_delete_policy[0].retention_duration_seconds == 0
    )
    error_message = "Copies live as long as the originals: 30 days, or until down."
  }

  assert {
    condition = toset([for r in google_storage_bucket_iam_member.copies : "${r.role} ${r.member}"]) == toset([
      "roles/storage.objectCreator serviceAccount:sa-data-uploader@test-project.iam.gserviceaccount.com",
      "roles/storage.objectViewer serviceAccount:sa-data-uploader@test-project.iam.gserviceaccount.com",
      "roles/storage.objectViewer serviceAccount:sa-ai-pre-adjudication@test-project.iam.gserviceaccount.com",
    ])
    error_message = "data-uploader creates and reads, ai-pre-adjudication reads, nobody else."
  }
}
