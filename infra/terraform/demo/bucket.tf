# The documents of claims and their copies, LLD 4.13. `terraform destroy` deletes both buckets with every file (D-041).

data "google_project" "this" {
  project_id = var.project_id
}

locals {
  document_rights = {
    "claims-api creates"  = { service = "claims-api", role = "roles/storage.objectCreator" }
    "claims-api reads"    = { service = "claims-api", role = "roles/storage.objectViewer" }
    "data-uploader reads" = { service = "data-uploader", role = "roles/storage.objectViewer" }
  }
  copy_rights = {
    "data-uploader creates"     = { service = "data-uploader", role = "roles/storage.objectCreator" }
    "data-uploader reads"       = { service = "data-uploader", role = "roles/storage.objectViewer" }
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
    origin          = [local.url["web"]]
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

# The copies that belong to AI pre-adjudication. No browser reads them, so there is no CORS rule.
resource "google_storage_bucket" "copies" {
  name                        = "${var.project_id}-data-uploader-documents"
  location                    = upper(var.region)
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true

  lifecycle_rule {
    action {
      type = "Delete"
    }
    condition {
      age = 30
    }
  }

  soft_delete_policy {
    retention_duration_seconds = 0
  }
}

resource "google_storage_bucket_iam_member" "copies" {
  for_each = local.copy_rights
  bucket   = google_storage_bucket.copies.name
  role     = each.value.role
  member   = "serviceAccount:sa-${each.value.service}@${var.project_id}.iam.gserviceaccount.com"
}
