# The AI's results. They stay after `down`, unlike everything else that holds data (D-049). LLD 4.18.
#
# Terraform refuses to delete the tables. Schemas and the view are the files that infra/local/setup.py uses too.

locals {
  schemas = "${path.module}/../../bigquery"
}

resource "google_bigquery_dataset" "pre_adjudication" {
  dataset_id                 = "pre_adjudication"
  location                   = var.region
  description                = "Results of AI pre-adjudication. No claimant ID, file name or document text."
  delete_contents_on_destroy = false
  depends_on                 = [google_project_service.api]
}

resource "google_bigquery_table" "results" {
  for_each            = toset(["runs", "agent_steps"])
  dataset_id          = google_bigquery_dataset.pre_adjudication.dataset_id
  table_id            = each.key
  schema              = file("${local.schemas}/${each.key}.json")
  clustering          = ["claim_id"]
  deletion_protection = true

  time_partitioning {
    type  = "DAY"
    field = "completed_at"
  }
}

# A run that was sent twice counts once.
resource "google_bigquery_table" "view" {
  dataset_id          = google_bigquery_dataset.pre_adjudication.dataset_id
  table_id            = "results"
  deletion_protection = false # holds no data

  view {
    query          = templatefile("${local.schemas}/results.sql", { dataset = "${var.project_id}.pre_adjudication" })
    use_legacy_sql = false
  }

  depends_on = [google_bigquery_table.results]
}

# Google's ready-made role for writing can also read, change and delete tables.
resource "google_project_iam_custom_role" "row_writer" {
  role_id     = "claimsRowWriter"
  title       = "Claims row writer"
  description = "Add rows to BigQuery tables, without reading or deleting them"
  permissions = ["bigquery.datasets.get", "bigquery.tables.get", "bigquery.tables.updateData"]
}

resource "google_bigquery_dataset_iam_member" "data_uploader_adds_rows" {
  dataset_id = google_bigquery_dataset.pre_adjudication.dataset_id
  role       = google_project_iam_custom_role.row_writer.name
  member     = "serviceAccount:${google_service_account.service["data-uploader"].email}"
}
