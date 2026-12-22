mock_provider "google" {
  source = "./tests/mocks"
}
mock_provider "random" {}

override_data {
  target = data.terraform_remote_state.base
  values = { outputs = { firebase_api_key = "public-key", firebase_project_id = "test-project" } }
}

variables {
  project_id = "test-project"
}

run "instances" {
  command = plan

  assert {
    condition = { for name, i in google_sql_database_instance.service : name => i.name } == {
      claims       = "claims-pg"
      adjudication = "adjudication-pg"
    }
    error_message = "One instance per database, LLD 4.14."
  }

  assert {
    condition = alltrue([for i in google_sql_database_instance.service :
      i.database_version == "POSTGRES_16" && i.region == "us-central1" &&
      i.settings[0].edition == "ENTERPRISE" && i.settings[0].tier == "db-f1-micro" && i.settings[0].disk_size == 10
    ])
    error_message = "Settings of LLD 4.14."
  }

  assert {
    condition = alltrue([for i in google_sql_database_instance.service :
      length(i.settings[0].ip_configuration[0].authorized_networks) == 0 &&
      i.settings[0].ip_configuration[0].ssl_mode == "ENCRYPTED_ONLY"
    ])
    error_message = "Only through the Cloud SQL connector, always encrypted."
  }

  assert {
    condition = alltrue([for name in ["claims", "adjudication"] :
      google_sql_database.service[name].instance == "${name}-pg" && google_sql_database.service[name].name == name &&
      google_sql_user.service[name].instance == "${name}-pg" && google_sql_user.service[name].name == name
    ])
    error_message = "Each user and database only on its own instance."
  }
}

run "down_keeps_nothing" {
  command = plan

  assert {
    condition = alltrue([for i in google_sql_database_instance.service :
      !i.deletion_protection && !i.settings[0].deletion_protection_enabled &&
      !i.settings[0].backup_configuration[0].enabled && !i.settings[0].final_backup_config[0].enabled &&
      !i.settings[0].retain_backups_on_delete
    ])
    error_message = "No protection from deletion and no backup."
  }

  assert {
    condition = alltrue([for name in ["claims", "adjudication"] :
      google_sql_database.service[name].deletion_policy == "ABANDON" &&
      google_sql_user.service[name].deletion_policy == "ABANDON"
    ])
    error_message = "They go with the instance. PostgreSQL refuses to delete a user that owns tables."
  }
}

run "secrets" {
  command = plan

  assert {
    condition = toset([for s in google_secret_manager_secret.database_url : s.secret_id]) == toset([
      "claims-database-url", "adjudication-database-url"
    ])
    error_message = "One secret per database, LLD 4.16."
  }

  assert {
    condition = toset([for r in google_secret_manager_secret_iam_member.reader : "${r.secret_id} ${r.role} ${r.member}"]) == toset([
      "claims-database-url roles/secretmanager.secretAccessor serviceAccount:sa-claims-api@test-project.iam.gserviceaccount.com",
      "claims-database-url roles/secretmanager.secretAccessor serviceAccount:sa-claims-worker@test-project.iam.gserviceaccount.com",
      "adjudication-database-url roles/secretmanager.secretAccessor serviceAccount:sa-adjudicator@test-project.iam.gserviceaccount.com",
    ])
    error_message = "Only the identities of LLD 4.10 read a secret."
  }
}
