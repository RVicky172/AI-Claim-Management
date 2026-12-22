# The documents of claims, LLD 4.13. `terraform destroy` deletes the bucket with every file in it (D-041).

data "google_project" "this" {
  project_id = var.project_id
}

locals {
  # Cloud Run's address is known before the web service exists.
  web_url = "https://web-${data.google_project.this.number}.${var.region}.run.app"

  document_rights = {
    "claims-api creates"        = { service = "claims-api", role = "roles/storage.objectCreator" }
    "claims-api reads"          = { service = "claims-api", role = "roles/storage.objectViewer" }
    "ai-pre-adjudication reads" = { service = "ai-pre-adjudication", role = "roles/storage.objectViewer" }
  }
}

resource "google_storage_bucket" "documents" {
  name                        = "${var.project_id}-claims-documents"
  location                    = upper(var.region)
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true

  cors {
    origin          = [local.web_url]
    method          = ["GET", "PUT"]
    response_header = ["Content-Type", "x-goog-content-length-range", "x-goog-if-generation-match"]
    max_age_seconds = 3600
  }

  lifecycle_rule {
    action {
      type = "Delete"
    }
    condition {
      age = 30
    }
  }

  soft_delete_policy {
    retention_duration_seconds = 0 # otherwise deleted files are kept, and billed, for 7 more days
  }
}

resource "google_storage_bucket_iam_member" "documents" {
  for_each = local.document_rights
  bucket   = google_storage_bucket.documents.name
  role     = each.value.role
  member   = "serviceAccount:sa-${each.value.service}@${var.project_id}.iam.gserviceaccount.com"
}
