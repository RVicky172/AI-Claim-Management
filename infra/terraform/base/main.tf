# What stays between demos. Nothing here runs. The list with reasons: docs/gcp/03-low-level-design.md 4.18.

data "google_project" "this" {
  project_id = var.project_id
}

locals {
  apis = toset([
    "aiplatform", "artifactregistry", "bigquery", "cloudresourcemanager", "cloudtrace", "compute", "iam",
    "iamcredentials", "identitytoolkit", "logging", "managedkafka", "monitoring", "run", "secretmanager", "serviceusage",
    "sqladmin", "storage", "sts",
  ])

  services = toset(["web", "claims-api", "claims-worker", "adjudicator", "ai-pre-adjudication", "data-uploader"])

  # LLD 4.10. Rights on one bucket or one secret are in ../demo, beside that bucket or secret.
  project_roles = {
    claims-api          = ["roles/cloudsql.client"]
    claims-worker       = ["roles/cloudsql.client", "roles/managedkafka.client"]
    adjudicator         = ["roles/cloudsql.client", "roles/managedkafka.client"]
    ai-pre-adjudication = ["roles/aiplatform.user"]
    # On Cloud Run logs are written for the services; on a virtual machine it does that itself.
    data-uploader = ["roles/managedkafka.client", "roles/logging.logWriter"]
  }
  grants = merge([for service, roles in local.project_roles : {
    for role in roles : "${service} ${role}" => { service = service, role = role }
  }]...)
}

resource "google_project_service" "api" {
  for_each           = local.apis
  service            = "${each.key}.googleapis.com"
  disable_on_destroy = false
}

resource "google_service_account" "service" {
  for_each     = local.services
  account_id   = "sa-${each.key}"
  display_name = each.key
  depends_on   = [google_project_service.api]
}

resource "google_project_iam_member" "service" {
  for_each = local.grants
  project  = var.project_id
  role     = each.value.role
  member   = "serviceAccount:${google_service_account.service[each.value.service].email}"
}

# claims-api signs upload and download addresses with its own identity, without a key file.
resource "google_service_account_iam_member" "claims_api_signs_urls" {
  service_account_id = google_service_account.service["claims-api"].name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = "serviceAccount:${google_service_account.service["claims-api"].email}"
}

resource "google_artifact_registry_repository" "claims" {
  repository_id = "claims"
  format        = "DOCKER"
  location      = var.region
  depends_on    = [google_project_service.api]

  # KEEP wins over DELETE. Cloud Run has its own copy of an image that runs, so this cannot stop a service.
  cleanup_policy_dry_run = false
  cleanup_policies {
    id     = "keep-newest-5-of-each-service"
    action = "KEEP"
    most_recent_versions {
      keep_count = 5
    }
  }
  cleanup_policies {
    id     = "delete-the-others"
    action = "DELETE"
    condition {
      tag_state = "ANY"
    }
  }
}

# Cloud Run fetches images with an identity of Google; the virtual machine fetches them with its own.
resource "google_artifact_registry_repository_iam_member" "data_uploader_fetches_images" {
  repository = google_artifact_registry_repository.claims.name
  location   = google_artifact_registry_repository.claims.location
  role       = "roles/artifactregistry.reader"
  member     = "serviceAccount:${google_service_account.service["data-uploader"].email}"
}

# Google cannot delete these settings, only change them.
resource "google_identity_platform_config" "sign_in" {
  authorized_domains = ["web-${data.google_project.this.number}.${var.region}.run.app"]

  sign_in {
    email {
      enabled           = true
      password_required = true
    }
    phone_number {
      enabled = false # Google always reports this block; without it every run would show a change
    }
  }

  client {
    permissions {
      disabled_user_signup = true # the operator creates the accounts
    }
  }

  depends_on = [google_project_service.api]
}
