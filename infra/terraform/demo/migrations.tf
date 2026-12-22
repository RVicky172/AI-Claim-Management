# Brings the tables of a database up to date. Up runs each job once and waits for it; later, every deployment runs it.

locals {
  migrations = {
    claims-api  = "claims"
    adjudicator = "adjudication"
  }
}

resource "google_cloud_run_v2_job" "migrations" {
  for_each            = local.migrations
  name                = "${each.key}-migrations"
  location            = var.region
  deletion_protection = false
  run_execution_token = "up"

  template {
    template {
      service_account = "sa-${each.key}@${var.project_id}.iam.gserviceaccount.com"
      max_retries     = 0
      timeout         = "300s"

      containers {
        image   = local.images[each.key]
        command = ["alembic", "upgrade", "head"]

        resources {
          limits = { cpu = "1", memory = "512Mi" }
        }
        env {
          name = "DATABASE_URL"
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.database_url[each.value].secret_id
              version = google_secret_manager_secret_version.database_url[each.value].version
            }
          }
        }
        volume_mounts {
          name       = "cloudsql"
          mount_path = "/cloudsql"
        }
      }

      volumes {
        name = "cloudsql"
        cloud_sql_instance {
          instances = ["${var.project_id}:${var.region}:${each.value}-pg"]
        }
      }
    }
  }

  # A deployment changes these, and up must not change them back (D-044).
  lifecycle {
    ignore_changes = [
      template[0].template[0].containers[0].image, template[0].labels, client, client_version, run_execution_token,
    ]
  }

  depends_on = [
    google_sql_database.service, google_sql_user.service, google_secret_manager_secret_iam_member.reader,
  ]
}
