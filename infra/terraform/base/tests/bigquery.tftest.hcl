# The results of AI pre-adjudication: LLD 4.18.

mock_provider "google" {
  mock_data "google_project" {
    defaults = { number = "123456789" }
  }
}

variables {
  project_id           = "test-project"
  github_repository_id = "1111"
  github_owner_id      = "2222"
}

run "tables" {
  command = plan

  assert {
    condition = (
      google_bigquery_dataset.pre_adjudication.dataset_id == "pre_adjudication" &&
      google_bigquery_dataset.pre_adjudication.location == "us-central1" &&
      !google_bigquery_dataset.pre_adjudication.delete_contents_on_destroy
    )
    error_message = "The dataset is never deleted together with results."
  }

  assert {
    condition = toset(keys(google_bigquery_table.results)) == toset(["runs", "agent_steps"]) && alltrue([
      for table in google_bigquery_table.results :
      table.deletion_protection && table.time_partitioning[0].type == "DAY" &&
      table.time_partitioning[0].field == "completed_at" && table.clustering == tolist(["claim_id"])
    ])
    error_message = "Two protected tables, by day and claim."
  }

  assert {
    condition = alltrue([
      for table in google_bigquery_table.results :
      length(setsubtract(["run_id", "claim_id", "completed_at"], [for column in jsondecode(table.schema) : column.name])) == 0
    ])
    error_message = "The columns come from infra/bigquery."
  }

  assert {
    condition = (
      strcontains(google_bigquery_table.view.view[0].query, "`test-project.pre_adjudication.runs`") &&
      !google_bigquery_table.view.view[0].use_legacy_sql
    )
    error_message = "The view reads the table runs of this project."
  }
}

run "who_may_write" {
  command = plan

  assert {
    condition = toset(google_project_iam_custom_role.row_writer.permissions) == toset([
      "bigquery.datasets.get", "bigquery.tables.get", "bigquery.tables.updateData"
    ])
    error_message = "What adding rows needs, and no reading or deleting."
  }

  assert {
    condition     = google_bigquery_dataset_iam_member.data_uploader_adds_rows.dataset_id == "pre_adjudication"
    error_message = "Only on this dataset."
  }
}
