# Used by every test: the image store holds one image of each service, and an older one of web.

mock_data "google_artifact_registry_docker_images" {
  defaults = {
    docker_images = [
      { self_link = "us-central1-docker.pkg.dev/test-project/claims/web@sha256:abc", tags = ["main", "commit"], image_name = "web", name = "", build_time = "", image_size_bytes = "", media_type = "", update_time = "", upload_time = "" },
      { self_link = "us-central1-docker.pkg.dev/test-project/claims/claims-api@sha256:abc", tags = ["main", "commit"], image_name = "claims-api", name = "", build_time = "", image_size_bytes = "", media_type = "", update_time = "", upload_time = "" },
      { self_link = "us-central1-docker.pkg.dev/test-project/claims/adjudicator@sha256:abc", tags = ["main", "commit"], image_name = "adjudicator", name = "", build_time = "", image_size_bytes = "", media_type = "", update_time = "", upload_time = "" },
      { self_link = "us-central1-docker.pkg.dev/test-project/claims/ai-pre-adjudication@sha256:abc", tags = ["main", "commit"], image_name = "ai-pre-adjudication", name = "", build_time = "", image_size_bytes = "", media_type = "", update_time = "", upload_time = "" },
      { self_link = "us-central1-docker.pkg.dev/test-project/claims/data-uploader@sha256:abc", tags = ["main", "commit"], image_name = "data-uploader", name = "", build_time = "", image_size_bytes = "", media_type = "", update_time = "", upload_time = "" },
      { self_link = "us-central1-docker.pkg.dev/test-project/claims/web@sha256:older", tags = ["commit"], image_name = "web", name = "", build_time = "", image_size_bytes = "", media_type = "", update_time = "", upload_time = "" },
    ]
  }
}
