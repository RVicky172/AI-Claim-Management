output "kafka_bootstrap" {
  description = "KAFKA_BOOTSTRAP of claims-worker and adjudicator."
  value       = var.kafka ? "${google_managed_kafka_cluster.claims[0].bootstrap_address}:9092" : "no Kafka"
}

output "cost_per_hour" {
  description = "Estimate from docs/gcp/02-high-level-design.md 3.8, without the services of feature 031."
  value       = var.kafka ? "about $0.25" : "about $0.02"
}

output "down" {
  value = "terraform -chdir=infra/terraform/demo destroy   (deletes all claims, documents and outcomes; they cannot be brought back)"
}
