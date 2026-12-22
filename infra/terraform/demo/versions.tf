terraform {
  required_version = ">= 1.11, < 2.0" # 1.11: write-only arguments keep passwords out of the state

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 8.12"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.9"
    }
  }

  # The bucket name contains the project ID, so it is not here: see ../README.md.
  backend "gcs" {
    prefix = "demo"
  }
}

provider "google" {
  project               = var.project_id
  region                = var.region
  billing_project       = var.project_id
  user_project_override = true # the sign-in API needs a project to count the calls for
}
