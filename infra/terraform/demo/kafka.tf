# The smallest cluster Google offers, LLD 4.15. It costs about $0.23 per hour, used or not.

resource "google_managed_kafka_cluster" "claims" {
  count      = var.kafka ? 1 : 0
  cluster_id = "claims-kafka"
  location   = var.region

  capacity_config {
    vcpu_count   = 3
    memory_bytes = 3 * 1024 * 1024 * 1024
  }

  gcp_config {
    access_config {
      network_configs {
        subnet = "projects/${var.project_id}/regions/${var.region}/subnetworks/default"
      }
    }
  }
}

# The same topics as infra/local/create-topics.sh; a test compares them.
resource "google_managed_kafka_topic" "claims" {
  for_each = var.kafka ? toset([
    "claim.submitted.v1", "claim.pre-adjudicated.v1", "claim.adjudicated.v1", "claim.reviewed.v1", "claims.dead-letter.v1",
    "failed-event.changed.v1", "failed-event.action-requested.v1"
  ]) : toset([])
  topic_id           = each.key
  cluster            = google_managed_kafka_cluster.claims[0].cluster_id
  location           = var.region
  partition_count    = 3
  replication_factor = 3
  configs            = { "retention.ms" = "604800000" } # 7 days
  deletion_policy    = "ABANDON"                        # goes with the cluster, whose deletion can then start at once
}
