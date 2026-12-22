variable "project_id" {
  description = "Google Cloud project. No default, so that nothing is created in the wrong one."
  type        = string
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "kafka" {
  description = "Create Kafka, the expensive part. Set it to false to try the rest for cents."
  type        = bool
  default     = true
}
