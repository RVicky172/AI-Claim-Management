variable "project_id" {
  description = "Google Cloud project. No default, so that nothing is created in the wrong one."
  type        = string
}

variable "github_repository_id" {
  description = "Number of the GitHub repository that may deploy, not its name."
  type        = string

  validation {
    condition     = can(regex("^[0-9]+$", var.github_repository_id))
    error_message = "Must be the number: gh api \"repos/{owner}/{repo}\" --jq .id"
  }
}

variable "github_owner_id" {
  description = "Number of the owner of that repository, not the name."
  type        = string

  validation {
    condition     = can(regex("^[0-9]+$", var.github_owner_id))
    error_message = "Must be the number: gh api \"repos/{owner}/{repo}\" --jq .owner.id"
  }
}

variable "region" {
  type    = string
  default = "us-central1"
}
