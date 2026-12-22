# Up a second time, after GitHub has stored a newer image: what runs is left alone (AC-19).

mock_provider "google" {
  source = "./tests/mocks"

  mock_ephemeral "google_secret_manager_secret_version" {
    defaults = { secret_data = "postgresql+asyncpg://claims:abc123@/claims?host=/cloudsql/test" }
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

run "up" {}

run "up_again_with_a_newer_image" {
  command = plan

  override_data {
    target = data.google_artifact_registry_docker_images.stored
    values = {
      docker_images = [
        { self_link = "us-central1-docker.pkg.dev/test-project/claims/web@sha256:second", tags = ["main", "commit"], image_name = "web", name = "", build_time = "", image_size_bytes = "", media_type = "", update_time = "", upload_time = "" },
        { self_link = "us-central1-docker.pkg.dev/test-project/claims/claims-api@sha256:second", tags = ["main", "commit"], image_name = "claims-api", name = "", build_time = "", image_size_bytes = "", media_type = "", update_time = "", upload_time = "" },
        { self_link = "us-central1-docker.pkg.dev/test-project/claims/adjudicator@sha256:second", tags = ["main", "commit"], image_name = "adjudicator", name = "", build_time = "", image_size_bytes = "", media_type = "", update_time = "", upload_time = "" },
        { self_link = "us-central1-docker.pkg.dev/test-project/claims/ai-pre-adjudication@sha256:second", tags = ["main", "commit"], image_name = "ai-pre-adjudication", name = "", build_time = "", image_size_bytes = "", media_type = "", update_time = "", upload_time = "" },
        { self_link = "us-central1-docker.pkg.dev/test-project/claims/data-uploader@sha256:second", tags = ["main", "commit"], image_name = "data-uploader", name = "", build_time = "", image_size_bytes = "", media_type = "", update_time = "", upload_time = "" },
        { self_link = "us-central1-docker.pkg.dev/test-project/claims/web@sha256:older", tags = ["commit"], image_name = "web", name = "", build_time = "", image_size_bytes = "", media_type = "", update_time = "", upload_time = "" },
      ]
    }
  }

  assert {
    condition     = alltrue([for image in local.images : endswith(image, "@sha256:second")])
    error_message = "This test needs a newer image."
  }

  assert {
    condition = alltrue(concat(
      [for s in google_cloud_run_v2_service.service : endswith(s.template[0].containers[0].image, "@sha256:abc")],
      [for w in google_cloud_run_v2_worker_pool.worker : endswith(w.template[0].containers[0].image, "@sha256:abc")],
      [for j in google_cloud_run_v2_job.migrations : endswith(j.template[0].template[0].containers[0].image, "@sha256:abc")],
    ))
    error_message = "Only a deployment changes the image that runs."
  }

  # Nothing deploys to the virtual machine, so there up brings the new image. The database is on its own disk.
  assert {
    condition     = strcontains(google_compute_instance.data_uploader[0].metadata_startup_script, "data-uploader@sha256:second")
    error_message = "Up gives data-uploader the newest stored image."
  }
}
