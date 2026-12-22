# GitHub deploys without a stored key. Who may sign in and which rights it gets: docs/gcp/03-low-level-design.md 4.10.

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "github"
  display_name              = "GitHub"
  depends_on                = [google_project_service.api]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github"

  # Numbers, because a name can be taken over after a renaming. The event, because `pull_request_target` runs for
  # a pull request and still says that it is on main.
  attribute_condition = join(" && ", [
    "assertion.repository_id == '${var.github_repository_id}'",
    "assertion.repository_owner_id == '${var.github_owner_id}'",
    "assertion.ref == 'refs/heads/main'",
    "assertion.event_name in ['push', 'workflow_dispatch']",
  ])
  attribute_mapping = {
    "google.subject"          = "assertion.sub"
    "attribute.repository_id" = "assertion.repository_id"
  }

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account" "deployer" {
  account_id   = "sa-deployer"
  display_name = "deployer"
  description  = "GitHub acts as this identity to deploy. It has no key."
  depends_on   = [google_project_service.api]
}

resource "google_service_account_iam_member" "github_acts_as_deployer" {
  service_account_id = google_service_account.deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository_id/${var.github_repository_id}"
}

# Smaller than Google's Cloud Run Developer, which can also create, delete and open a shell. Tried with gcloud: 031 T003.
resource "google_project_iam_custom_role" "deployer" {
  role_id     = "claimsDeployer"
  title       = "Claims deployer"
  description = "Change which image runs in Cloud Run, and run migration jobs"
  permissions = [
    "run.services.get", "run.services.list", "run.services.update",
    "run.workerpools.get", "run.workerpools.list", "run.workerpools.update",
    "run.jobs.get", "run.jobs.list", "run.jobs.update", "run.jobs.run",
    "run.revisions.get", "run.revisions.list",
    "run.executions.get", "run.operations.get",
  ]
}

resource "google_project_iam_member" "deployer" {
  project = var.project_id
  role    = google_project_iam_custom_role.deployer.name
  member  = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_artifact_registry_repository_iam_member" "deployer_stores_images" {
  repository = google_artifact_registry_repository.claims.name
  location   = google_artifact_registry_repository.claims.location
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.deployer.email}"
}

# Google asks for this right on the identity with which the new version will run. GitHub never deploys data-uploader.
resource "google_service_account_iam_member" "deployer_uses_service" {
  for_each           = { for name, account in google_service_account.service : name => account if name != "data-uploader" }
  service_account_id = each.value.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.deployer.email}"
}
