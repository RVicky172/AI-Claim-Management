# eventkit

**Owner:** Platform team · **Status:** not built yet (feature 001)

Small Python library shared by claims-api and adjudicator: Kafka sign-in for local and Google Cloud, the consumer
loop (manual commit, dead letter, clean shutdown), the outbox relay, and JSON logging with trace IDs.

No business logic. If the word "claim" appears in this code, it belongs in a service.
