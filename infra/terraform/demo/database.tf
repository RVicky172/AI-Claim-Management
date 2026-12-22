# Each service with a database has its own instance, password and secret (D-042).
#
# Protection from deletion and backups are off on purpose: `terraform destroy` after a demo must leave nothing (D-041).
# A system with real data needs the opposite.

locals {
  readers = {
    claims       = ["claims-api", "claims-worker"]
    adjudication = ["adjudicator"]
  }
  databases = toset(keys(local.readers))
  secret_readers = merge([for database, services in local.readers : {
    for service in services : "${database} ${service}" => { database = database, service = service }
  }]...)
}

resource "google_sql_database_instance" "service" {
  for_each            = local.databases
  name                = "${each.key}-pg"
  database_version    = "POSTGRES_16"
  region              = var.region
  deletion_protection = false

  settings {
    edition                     = "ENTERPRISE"
    tier                        = "db-f1-micro"
    disk_size                   = 10
    disk_autoresize             = false
    deletion_protection_enabled = false
    retain_backups_on_delete    = false

    backup_configuration {
      enabled = false
    }

    final_backup_config {
      enabled = false
    }

    # A public address, but no network may use it: only the Cloud SQL connector, which checks the identity.
    ip_configuration {
      ipv4_enabled = true
      ssl_mode     = "ENCRYPTED_ONLY"
    }
  }
}

resource "google_sql_database" "service" {
  for_each        = local.databases
  name            = each.key
  instance        = google_sql_database_instance.service[each.key].name
  deletion_policy = "ABANDON" # goes with the instance
}

# The password never reaches the state: it is created in memory and stored in the secret. The database user takes it
# from the secret, so both agree even if an apply stops between the two and is repeated.
ephemeral "random_password" "database" {
  for_each = local.databases
  length   = 32
  special  = false # it becomes part of an address
}

resource "google_secret_manager_secret" "database_url" {
  for_each  = local.databases
  secret_id = "${each.key}-database-url"

  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_version" "database_url" {
  for_each = local.databases
  secret   = google_secret_manager_secret.database_url[each.key].id
  secret_data_wo = join("", [
    "postgresql+asyncpg://${each.key}:${ephemeral.random_password.database[each.key].result}@/${each.key}",
    "?host=/cloudsql/${var.project_id}:${var.region}:${each.key}-pg",
  ])
  secret_data_wo_version = 1
}

ephemeral "google_secret_manager_secret_version" "database_url" {
  for_each = local.databases
  secret   = google_secret_manager_secret_version.database_url[each.key].secret
}

resource "google_sql_user" "service" {
  for_each = local.databases
  name     = each.key
  instance = google_sql_database_instance.service[each.key].name
  password_wo = regex(
    "^[^:]+://[^:]+:([^@]+)@", ephemeral.google_secret_manager_secret_version.database_url[each.key].secret_data
  )[0]
  password_wo_version = 1
  deletion_policy     = "ABANDON" # PostgreSQL refuses to delete a user that owns tables; it goes with the instance
}

resource "google_secret_manager_secret_iam_member" "reader" {
  for_each  = local.secret_readers
  secret_id = google_secret_manager_secret.database_url[each.value.database].secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:sa-${each.value.service}@${var.project_id}.iam.gserviceaccount.com"
}
