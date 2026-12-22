#!/usr/bin/env bash
# Creates the topics. Safe to repeat.
set -euo pipefail
for topic in claim.submitted.v1 claim.pre-adjudicated.v1 claim.adjudicated.v1 claim.reviewed.v1 claims.dead-letter.v1 failed-event.changed.v1 failed-event.action-requested.v1; do
  /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:19092 --create --if-not-exists \
    --topic "$topic" --partitions 3 --replication-factor 1 --config retention.ms=604800000
done
