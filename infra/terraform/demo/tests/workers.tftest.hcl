# Workers against LLD 4.9, 4.10 and 4.16.

mock_provider "google" {
  source = "./tests/mocks"

  mock_data "google_project" {
    defaults = { number = "123456789" }
  }
  override_resource {
    target          = google_managed_kafka_cluster.claims
    override_during = plan
    values          = { bootstrap_address = "bootstrap.example.com" }
  }
}
mock_provider "random" {}

override_data {
  target = data.terraform_remote_state.base
  values = { outputs = { firebase_api_key = "public-key", firebase_project_id = "test-project" } }
}

variables {
  project_id = "test-project"
}

run "both_workers" {
  command = plan

  assert {
    condition = {
      for name, w in google_cloud_run_v2_worker_pool.worker : name => join(" ", [
        w.template[0].containers[0].image,
        join(" ", w.template[0].containers[0].command),
        w.template[0].service_account,
        one(one(w.template[0].volumes).cloud_sql_instance[0].instances),
      ])
      } == {
      claims-worker = join(" ", [
        "us-central1-docker.pkg.dev/test-project/claims/claims-api@sha256:abc", "python -m claims_api.worker",
        "sa-claims-worker@test-project.iam.gserviceaccount.com", "test-project:us-central1:claims-pg",
      ])
      adjudicator = join(" ", [
        "us-central1-docker.pkg.dev/test-project/claims/adjudicator@sha256:abc", "python -m adjudicator",
        "sa-adjudicator@test-project.iam.gserviceaccount.com", "test-project:us-central1:adjudication-pg",
      ])
    }
    error_message = "claims-worker uses the image of claims-api; each has its own identity and database."
  }

  assert {
    condition = alltrue([
      for name, w in google_cloud_run_v2_worker_pool.worker :
      w.name == name && !w.deletion_protection && w.scaling[0].manual_instance_count == 1 &&
      w.template[0].containers[0].resources[0].limits["cpu"] == "1" &&
      w.template[0].containers[0].resources[0].limits["memory"] == "512Mi"
    ])
    error_message = "One instance of each, 1 CPU and 512 MiB."
  }

  assert {
    condition = alltrue([
      for w in google_cloud_run_v2_worker_pool.worker :
      w.template[0].vpc_access[0].egress == "PRIVATE_RANGES_ONLY" &&
      w.template[0].vpc_access[0].network_interfaces[0].network == "default" &&
      w.template[0].vpc_access[0].network_interfaces[0].subnetwork == "default"
    ])
    error_message = "Kafka is reachable only through the private network."
  }

  assert {
    condition = alltrue([
      for p in [for w in google_cloud_run_v2_worker_pool.worker : w.template[0].containers[0].startup_probe[0]] :
      p.tcp_socket[0].port == 8081 && p.period_seconds * p.failure_threshold == 120
    ])
    error_message = "At most 120 seconds until connected to Kafka and the database."
  }
}

run "settings" {
  command = plan

  assert {
    condition = {
      for name, w in google_cloud_run_v2_worker_pool.worker : name => {
        for e in w.template[0].containers[0].env :
        e.name => length(e.value_source) > 0 ? e.value_source[0].secret_key_ref[0].secret : e.value
      }
      } == {
      claims-worker = {
        GOOGLE_CLOUD_PROJECT = "test-project"
        KAFKA_BOOTSTRAP      = "bootstrap.example.com:9092"
        KAFKA_AUTH           = "google"
        READY_PORT           = "8081"
        DATABASE_URL         = "claims-database-url"
      }
      adjudicator = {
        GOOGLE_CLOUD_PROJECT     = "test-project"
        KAFKA_BOOTSTRAP          = "bootstrap.example.com:9092"
        KAFKA_AUTH               = "google"
        READY_PORT               = "8081"
        DATABASE_URL             = "adjudication-database-url"
        AI_PRE_ADJUDICATION_URL  = "https://ai-pre-adjudication-123456789.us-central1.run.app"
        AI_PRE_ADJUDICATION_AUTH = "google"
      }
    }
    error_message = "Settings of LLD 4.16."
  }
}

run "without_kafka" {
  command = plan
  variables {
    kafka = false
  }

  assert {
    condition     = length(google_cloud_run_v2_worker_pool.worker) == 0 && length(google_cloud_run_v2_service.service) == 3
    error_message = "Without Kafka there are services but no workers."
  }

  assert {
    condition     = output.web_url == "https://web-123456789.us-central1.run.app"
    error_message = "Up ends with the address of the website."
  }
}
