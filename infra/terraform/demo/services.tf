# web, claims-api and ai-pre-adjudication: LLD 4.9 (size), 4.10 (identity, callers) and 4.16 (settings).

data "terraform_remote_state" "base" {
  backend = "gcs"
  config = {
    bucket = "${var.project_id}-terraform-state"
    prefix = "base"
  }
}

locals {
  # Cloud Run's addresses are known before the services exist.
  url = {
    for name in ["web", "claims-api", "ai-pre-adjudication"] :
    name => "https://${name}-${data.google_project.this.number}.${var.region}.run.app"
  }

  services = {
    web = {
      memory      = "256Mi"
      instances   = 2
      concurrency = 200
      timeout     = "10s"
      check       = "/health/live"
      caller      = "allUsers"
      database    = null
      settings = {
        API_URL               = local.url["claims-api"]
        STORAGE_URL           = "https://storage.googleapis.com"
        FIREBASE_API_KEY      = data.terraform_remote_state.base.outputs.firebase_api_key
        FIREBASE_PROJECT_ID   = data.terraform_remote_state.base.outputs.firebase_project_id
        FIREBASE_EMULATOR_URL = "" # must be set, and empty
      }
    }
    claims-api = {
      memory      = "512Mi"
      instances   = 2
      concurrency = 80
      timeout     = "30s"
      check       = "/health/ready"
      caller      = "allUsers" # the API itself checks the token of every user
      database    = "claims"
      settings = {
        GOOGLE_CLOUD_PROJECT = var.project_id
        GCP_PROJECT          = var.project_id
        ALLOWED_ORIGINS      = local.url["web"]
        DOCUMENTS_BUCKET     = google_storage_bucket.documents.name
      }
    }
    ai-pre-adjudication = {
      memory      = "1Gi"
      instances   = 3
      concurrency = 8
      timeout     = "60s"
      check       = "/health/live"
      caller      = "serviceAccount:sa-data-uploader@${var.project_id}.iam.gserviceaccount.com"
      database    = null
      settings = {
        GOOGLE_CLOUD_PROJECT = var.project_id
        GCP_PROJECT          = var.project_id
        DOCUMENTS_BUCKET     = google_storage_bucket.copies.name
        AI_PROVIDER          = var.ai_provider
        AI_MODEL             = "gemini-3.5-flash-lite"
      }
    }
  }
}

resource "google_cloud_run_v2_service" "service" {
  for_each            = local.services
  name                = each.key
  location            = var.region
  deletion_protection = false

  template {
    service_account                  = "sa-${each.key}@${var.project_id}.iam.gserviceaccount.com"
    max_instance_request_concurrency = each.value.concurrency
    timeout                          = each.value.timeout

    scaling {
      min_instance_count = 0
      max_instance_count = each.value.instances
    }

    containers {
      image = local.images[each.key]

      ports {
        container_port = 8080
      }
      resources {
        limits   = { cpu = "1", memory = each.value.memory }
        cpu_idle = true # pay for the CPU only during requests; Google's default with own limits is always
      }
      startup_probe {
        period_seconds    = 5
        timeout_seconds   = 3
        failure_threshold = 12
        http_get {
          path = each.value.check
          port = 8080
        }
      }
      dynamic "env" {
        for_each = each.value.settings
        content {
          name  = env.key
          value = env.value
        }
      }
      dynamic "env" {
        for_each = each.value.database[*]
        content {
          name = "DATABASE_URL"
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.database_url[env.value].secret_id
              version = google_secret_manager_secret_version.database_url[env.value].version
            }
          }
        }
      }
      dynamic "volume_mounts" {
        for_each = each.value.database[*]
        content {
          name       = "cloudsql"
          mount_path = "/cloudsql"
        }
      }
    }

    dynamic "volumes" {
      for_each = each.value.database[*]
      content {
        name = "cloudsql"
        cloud_sql_instance {
          instances = ["${var.project_id}:${var.region}:${volumes.value}-pg"]
        }
      }
    }
  }

  # A deployment changes these, and up must not change them back (D-044).
  lifecycle {
    ignore_changes = [template[0].containers[0].image, template[0].labels, traffic, client, client_version]
  }

  depends_on = [
    google_cloud_run_v2_job.migrations, google_storage_bucket_iam_member.documents, google_storage_bucket_iam_member.copies,
  ]
}

resource "google_cloud_run_v2_service_iam_member" "caller" {
  for_each = local.services
  name     = google_cloud_run_v2_service.service[each.key].name
  location = var.region
  role     = "roles/run.invoker"
  member   = each.value.caller
}
