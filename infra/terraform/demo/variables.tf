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

variable "ai_provider" {
  description = "Who reads the documents: gemini, or fake, which knows only the sample files. Tell the audience if it is fake."
  type        = string
  default     = "gemini"

  validation {
    condition     = contains(["gemini", "fake"], var.ai_provider)
    error_message = "Must be gemini or fake."
  }
}
