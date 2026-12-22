variable "project_id" {
  description = "Google Cloud project. No default, so that nothing is created in the wrong one."
  type        = string
}

variable "region" {
  type    = string
  default = "us-central1"
}
