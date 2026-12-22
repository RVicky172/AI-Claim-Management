# Admins create users and change roles on the admin page (044), through claims-api. LLD 4.10.

# Google cannot limit this to our admin endpoints. So the role has no right to delete, and nothing about settings.
resource "google_project_iam_custom_role" "user_admin" {
  role_id     = "claimsUserAdmin"
  title       = "Claims user admin"
  description = "List and create users, set their role and end their sessions, without deleting them"
  permissions = ["firebaseauth.users.create", "firebaseauth.users.get", "firebaseauth.users.update"]
}

resource "google_project_iam_member" "claims_api_manages_users" {
  project = var.project_id
  role    = google_project_iam_custom_role.user_admin.name
  member  = "serviceAccount:${google_service_account.service["claims-api"].email}"
}
