# The newest stored image of every service, tag main. Terraform reads this while planning, so if one is missing it stops
# before anything is created. GitHub stores the images: ../../deploy.py.

locals {
  image_names = ["web", "claims-api", "adjudicator", "ai-pre-adjudication", "data-uploader"]
  image_store = "${var.region}-docker.pkg.dev/${var.project_id}/claims"

  # The address ends with the fixed digest, not with the tag.
  images = {
    for name in local.image_names : name => one([
      for image in data.google_artifact_registry_docker_images.stored.docker_images : image.self_link
      if startswith(image.self_link, "${local.image_store}/${name}@") && contains(image.tags, "main")
    ])
  }
}

data "google_artifact_registry_docker_images" "stored" {
  location      = var.region
  repository_id = "claims"

  lifecycle {
    postcondition {
      condition = alltrue([for name in local.image_names : anytrue([
        for image in self.docker_images :
        startswith(image.self_link, "${local.image_store}/${name}@") && contains(image.tags, "main")
      ])])
      error_message = "No stored image with the tag main for: ${join(", ", [
        for name in local.image_names : name if !anytrue([
          for image in self.docker_images :
          startswith(image.self_link, "${local.image_store}/${name}@") && contains(image.tags, "main")
        ])
      ])}. A push to main that affects the service stores one."
    }
  }
}
