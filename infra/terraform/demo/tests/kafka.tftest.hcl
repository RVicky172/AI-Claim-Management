mock_provider "google" {
  source = "./tests/mocks"
}
mock_provider "random" {}

override_data {
  target = data.terraform_remote_state.base
  values = { outputs = { firebase_api_key = "public-key", firebase_project_id = "test-project" } }
}

variables {
  project_id = "test-project"
}

run "cluster" {
  command = plan

  assert {
    condition = (
      google_managed_kafka_cluster.claims[0].cluster_id == "claims-kafka" &&
      google_managed_kafka_cluster.claims[0].location == "us-central1" &&
      google_managed_kafka_cluster.claims[0].capacity_config[0].vcpu_count == "3" &&
      google_managed_kafka_cluster.claims[0].capacity_config[0].memory_bytes == "3221225472"
    )
    error_message = "The smallest cluster, LLD 4.15."
  }

  assert {
    condition = toset(keys(google_managed_kafka_topic.claims)) == toset([
      "claim.submitted.v1", "claim.pre-adjudicated.v1", "claim.adjudicated.v1", "claim.reviewed.v1",
      "claims.dead-letter.v1", "failed-event.changed.v1", "failed-event.action-requested.v1"
    ])
    error_message = "The seven topics."
  }

  assert {
    condition = alltrue([for t in google_managed_kafka_topic.claims :
      t.partition_count == 3 && t.replication_factor == 3 && t.configs["retention.ms"] == "604800000" &&
      t.deletion_policy == "ABANDON"
    ])
    error_message = "3 partitions, 3 copies, 7 days; topics go with the cluster, so its deletion starts at once."
  }

  assert {
    condition     = output.cost_per_hour == "about $0.32"
    error_message = "Kafka 0.23, two databases 0.02, two workers 0.05, virtual machine with disks 0.02."
  }

  assert {
    condition     = strcontains(output.down, "destroy") && strcontains(output.down, "cannot be brought back")
    error_message = "Up ends with the command for down and its warning."
  }
}

run "without_kafka" {
  command = plan
  variables {
    kafka = false
  }

  assert {
    condition     = length(google_managed_kafka_cluster.claims) == 0 && length(google_managed_kafka_topic.claims) == 0
    error_message = "The first real run leaves Kafka out."
  }

  assert {
    condition     = output.cost_per_hour == "about $0.02"
    error_message = "Cost without Kafka."
  }
}
