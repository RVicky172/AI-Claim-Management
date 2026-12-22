# claims-worker and adjudicator read Kafka, so they exist only together with it. LLD 4.9, 4.10 and 4.16.
#
# Attention: Cloud Run reports a worker that never connects as created, after 5 minutes. After up, look at its log.

locals {
  worker_settings = {
    GOOGLE_CLOUD_PROJECT = var.project_id
    KAFKA_BOOTSTRAP      = one([for c in google_managed_kafka_cluster.claims : "${c.bootstrap_address}:9092"])
    KAFKA_AUTH           = "google"
    READY_PORT           = "8081"
  }
  workers = {
    claims-worker = {
      image    = local.images["claims-api"]
      command  = ["python", "-m", "claims_api.worker"]
      database = "claims"
      settings = {}
    }
    adjudicator = {
      image    = local.images["adjudicator"]
      command  = ["python", "-m", "adjudicator"]
      database = "adjudication"
      settings = {
        AI_PRE_ADJUDICATION_URL  = local.url["ai-pre-adjudication"]
        AI_PRE_ADJUDICATION_AUTH = "google"
      }
    }
  }
}

resource "google_cloud_run_v2_worker_pool" "worker" {
  for_each            = { for name, worker in local.workers : name => worker if var.kafka }
  name                = each.key
  location            = var.region
  deletion_protection = false

  scaling {
    manual_instance_count = 1
  }

  template {
    service_account = "sa-${each.key}@${var.project_id}.iam.gserviceaccount.com"

    containers {
      image   = each.value.image
      command = each.value.command

      resources {
        limits = { cpu = "1", memory = "512Mi" }
      }
      # The port opens when the worker is connected to Kafka and its database.
      startup_probe {
        period_seconds    = 10
        timeout_seconds   = 3
        failure_threshold = 12
        tcp_socket {
          port = 8081
        }
      }
      dynamic "env" {
        for_each = merge(local.worker_settings, each.value.settings)
        content {
          name  = env.key
          value = env.value
        }
      }
      env {
        name = "DATABASE_URL"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.database_url[each.value.database].secret_id
            version = google_secret_manager_secret_version.database_url[each.value.database].version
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
        instances = ["${var.project_id}:${var.region}:${each.value.database}-pg"]
      }
    }

    vpc_access {
      egress = "PRIVATE_RANGES_ONLY"
      network_interfaces {
        network    = "default"
        subnetwork = "default"
      }
    }
  }

  # A deployment changes these, and up must not change them back (D-044).
  lifecycle {
    ignore_changes = [
      template[0].containers[0].image, template[0].labels, instance_splits, client, client_version,
    ]
  }

  depends_on = [
    google_cloud_run_v2_job.migrations, google_cloud_run_v2_service_iam_member.caller, google_managed_kafka_topic.claims,
  ]
}
