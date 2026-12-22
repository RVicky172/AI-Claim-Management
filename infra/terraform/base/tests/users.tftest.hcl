# claims-api manages users for the admin page (044): LLD 4.10.

mock_provider "google" {
  mock_data "google_project" {
    defaults = { number = "123456789" }
  }
  mock_resource "google_iam_workload_identity_pool" {
    defaults = { name = "projects/123456789/locations/global/workloadIdentityPools/github" }
  }
  mock_resource "google_service_account" {
    defaults = {
      name  = "projects/test-project/serviceAccounts/sa-service@test-project.iam.gserviceaccount.com"
      email = "sa-service@test-project.iam.gserviceaccount.com"
    }
  }
}

override_resource {
  target = google_service_account.deployer
  values = {
    name  = "projects/test-project/serviceAccounts/sa-deployer@test-project.iam.gserviceaccount.com"
    email = "sa-deployer@test-project.iam.gserviceaccount.com"
  }
}

override_resource {
  target = google_service_account.service["claims-api"]
  values = {
    name  = "projects/test-project/serviceAccounts/sa-claims-api@test-project.iam.gserviceaccount.com"
    email = "sa-claims-api@test-project.iam.gserviceaccount.com"
  }
}

variables {
  project_id           = "test-project"
  github_repository_id = "1111"
  github_owner_id      = "2222"
}

run "user_admin" {
  command = apply

  # An exact list, so that no wider right can be added unnoticed.
  assert {
    condition = toset(google_project_iam_custom_role.user_admin.permissions) == toset([
      "firebaseauth.users.create", "firebaseauth.users.get", "firebaseauth.users.update"
    ])
    error_message = "List, create and change users, and no deleting."
  }

  assert {
    condition = (
      google_project_iam_member.claims_api_manages_users.role == google_project_iam_custom_role.user_admin.name &&
      google_project_iam_member.claims_api_manages_users.member == "serviceAccount:sa-claims-api@test-project.iam.gserviceaccount.com"
    )
    error_message = "Only claims-api, and only with this role."
  }
}
