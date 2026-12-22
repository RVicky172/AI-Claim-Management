# Public values: every browser that opens the website receives them.

output "firebase_project_id" {
  value = var.project_id
}

output "firebase_api_key" {
  value = nonsensitive(google_identity_platform_config.sign_in.client[0].api_key)
}
