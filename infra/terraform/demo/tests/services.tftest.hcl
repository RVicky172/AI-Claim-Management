# Services and migration jobs against LLD 4.9, 4.10 and 4.16.

mock_provider "google" {
  source = "./tests/mocks"

  mock_data "google_project" {
    defaults = { number = "123456789" }
  }
}
mock_provider "random" {}

override_data {
  target = data.terraform_remote_state.base
  values = { outputs = { firebase_api_key = "public-key", firebase_project_id = "test-project" } }
}

variables {
  project_id  = "test-project"
  ai_provider = "gemini" # a local file may say something else
}

run "the_reader_has_a_known_name" {
  command = plan
  variables {
    ai_provider = "none"
  }
  expect_failures = [var.ai_provider]
}

run "images" {
  command = plan

  assert {
    condition = { for name, s in google_cloud_run_v2_service.service : name => s.template[0].containers[0].image } == {
      for name in ["web", "claims-api", "ai-pre-adjudication"] :
      name => "us-central1-docker.pkg.dev/test-project/claims/${name}@sha256:abc"
    }
    error_message = "The newest stored image, tag main, by its fixed digest."
  }

  assert {
    condition = { for name, j in google_cloud_run_v2_job.migrations : j.name => j.template[0].template[0].containers[0].image } == {
      "claims-api-migrations"  = "us-central1-docker.pkg.dev/test-project/claims/claims-api@sha256:abc"
      "adjudicator-migrations" = "us-central1-docker.pkg.dev/test-project/claims/adjudicator@sha256:abc"
    }
    error_message = "A migration job uses the image of its service."
  }
}

run "size" {
  command = plan

  assert {
    condition = {
      for name, s in google_cloud_run_v2_service.service : name => join(" ", [
        s.template[0].containers[0].resources[0].limits["cpu"],
        s.template[0].containers[0].resources[0].limits["memory"],
        "${s.template[0].scaling[0].min_instance_count}-${s.template[0].scaling[0].max_instance_count}",
        s.template[0].max_instance_request_concurrency,
        s.template[0].timeout,
      ])
      } == {
      web                 = "1 256Mi 0-2 200 10s"
      claims-api          = "1 512Mi 0-2 80 30s"
      ai-pre-adjudication = "1 1Gi 0-3 8 60s"
    }
    error_message = "CPU, memory, instances, concurrency and timeout of LLD 4.9."
  }

  assert {
    condition     = alltrue([for s in google_cloud_run_v2_service.service : s.template[0].containers[0].resources[0].cpu_idle])
    error_message = "CPU is paid only during requests. Without this line Google bills it all the time."
  }

  assert {
    condition = alltrue([
      for name, s in google_cloud_run_v2_service.service :
      s.name == name && s.location == "us-central1" && !s.deletion_protection &&
      s.template[0].service_account == "sa-${name}@test-project.iam.gserviceaccount.com"
    ])
    error_message = "Own identity for each service, and down may delete it."
  }
}

run "start_checks" {
  command = plan

  assert {
    condition = { for name, s in google_cloud_run_v2_service.service : name => s.template[0].containers[0].startup_probe[0].http_get[0].path } == {
      web                 = "/health/live"
      claims-api          = "/health/ready"
      ai-pre-adjudication = "/health/live"
    }
    error_message = "claims-api also asks its database."
  }

  assert {
    condition = alltrue([
      for p in [for s in google_cloud_run_v2_service.service : s.template[0].containers[0].startup_probe[0]] :
      p.period_seconds * p.failure_threshold == 60 && p.timeout_seconds == 3 && p.http_get[0].port == 8080
    ])
    error_message = "At most 60 seconds to answer."
  }
}

run "settings" {
  command = plan

  assert {
    condition = { for e in google_cloud_run_v2_service.service["web"].template[0].containers[0].env : e.name => e.value } == {
      API_URL               = "https://claims-api-123456789.us-central1.run.app"
      STORAGE_URL           = "https://storage.googleapis.com"
      FIREBASE_API_KEY      = "public-key"
      FIREBASE_PROJECT_ID   = "test-project"
      FIREBASE_EMULATOR_URL = ""
    }
    error_message = "web, LLD 4.16."
  }

  assert {
    condition = {
      for e in google_cloud_run_v2_service.service["claims-api"].template[0].containers[0].env : e.name => e.value
      if length(e.value_source) == 0
      } == {
      GOOGLE_CLOUD_PROJECT = "test-project"
      GCP_PROJECT          = "test-project"
      ALLOWED_ORIGINS      = "https://web-123456789.us-central1.run.app"
      DOCUMENTS_BUCKET     = "test-project-claims-documents"
    }
    error_message = "claims-api, LLD 4.16; no setting of an emulator."
  }

  assert {
    condition = { for e in google_cloud_run_v2_service.service["ai-pre-adjudication"].template[0].containers[0].env : e.name => e.value } == {
      GOOGLE_CLOUD_PROJECT = "test-project"
      GCP_PROJECT          = "test-project"
      DOCUMENTS_BUCKET     = "test-project-data-uploader-documents"
      AI_PROVIDER          = "gemini"
      AI_MODEL             = "gemini-3.5-flash-lite"
    }
    error_message = "ai-pre-adjudication, LLD 4.16 and 4.17; no secret."
  }

  assert {
    condition = [
      for e in google_cloud_run_v2_service.service["claims-api"].template[0].containers[0].env :
      "${e.name} ${e.value_source[0].secret_key_ref[0].secret}" if length(e.value_source) > 0
    ] == ["DATABASE_URL claims-database-url"]
    error_message = "The database address comes from the secret."
  }

  assert {
    condition = (
      one(google_cloud_run_v2_service.service["claims-api"].template[0].volumes).cloud_sql_instance[0].instances ==
      toset(["test-project:us-central1:claims-pg"]) &&
      one(google_cloud_run_v2_service.service["claims-api"].template[0].containers[0].volume_mounts).mount_path == "/cloudsql" &&
      length(google_cloud_run_v2_service.service["web"].template[0].volumes) == 0 &&
      length(google_cloud_run_v2_service.service["ai-pre-adjudication"].template[0].volumes) == 0
    )
    error_message = "Only claims-api reaches a database, and only its own."
  }
}

run "who_may_call" {
  command = plan

  assert {
    condition = { for name, r in google_cloud_run_v2_service_iam_member.caller : name => "${r.role} ${r.member}" } == {
      web                 = "roles/run.invoker allUsers"
      claims-api          = "roles/run.invoker allUsers"
      ai-pre-adjudication = "roles/run.invoker serviceAccount:sa-data-uploader@test-project.iam.gserviceaccount.com"
    }
    error_message = "ai-pre-adjudication answers only data-uploader."
  }
}

run "migrations" {
  command = plan

  assert {
    condition = alltrue([
      for j in google_cloud_run_v2_job.migrations :
      j.template[0].template[0].containers[0].command == tolist(["alembic", "upgrade", "head"]) &&
      j.template[0].template[0].max_retries == 0 && j.template[0].template[0].timeout == "300s" &&
      j.template[0].template[0].containers[0].resources[0].limits["memory"] == "512Mi" &&
      j.run_execution_token == "up" && !j.deletion_protection
    ])
    error_message = "Run once by up, which waits until it has succeeded; no retry; at most 5 minutes."
  }

  assert {
    condition = {
      for name, j in google_cloud_run_v2_job.migrations : name => join(" ", [
        j.template[0].template[0].service_account,
        one(j.template[0].template[0].containers[0].env).value_source[0].secret_key_ref[0].secret,
        one(one(j.template[0].template[0].volumes).cloud_sql_instance[0].instances),
      ])
      } == {
      claims-api  = "sa-claims-api@test-project.iam.gserviceaccount.com claims-database-url test-project:us-central1:claims-pg"
      adjudicator = "sa-adjudicator@test-project.iam.gserviceaccount.com adjudication-database-url test-project:us-central1:adjudication-pg"
    }
    error_message = "Identity, secret and database of its own service."
  }
}

run "missing_images" {
  command = plan

  override_data {
    target = data.google_artifact_registry_docker_images.stored
    values = {
      docker_images = [
        { self_link = "us-central1-docker.pkg.dev/test-project/claims/claims-api@sha256:abc", tags = ["main", "commit"], image_name = "claims-api", name = "", build_time = "", image_size_bytes = "", media_type = "", update_time = "", upload_time = "" },
        { self_link = "us-central1-docker.pkg.dev/test-project/claims/web@sha256:older", tags = ["commit"], image_name = "web", name = "", build_time = "", image_size_bytes = "", media_type = "", update_time = "", upload_time = "" },
      ]
    }
  }

  expect_failures = [data.google_artifact_registry_docker_images.stored]
}
