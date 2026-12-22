# How GitHub signs in, what it may do, and how many images are kept. LLD 4.10 and 4.18.

mock_provider "google" {
  mock_data "google_project" {
    defaults = { number = "123456789" }
  }
  mock_resource "google_iam_workload_identity_pool" {
    defaults = { name = "projects/123456789/locations/global/workloadIdentityPools/github" }
  }
  mock_resource "google_service_account" {
    defaults = {
      name  = "projects/test-project/serviceAccounts/sa-service@test-project.iam.gserviceaccount.com"
      email = "sa-service@test-project.iam.gserviceaccount.com"
    }
  }
}

override_resource {
  target = google_service_account.deployer
  values = {
    name  = "projects/test-project/serviceAccounts/sa-deployer@test-project.iam.gserviceaccount.com"
    email = "sa-deployer@test-project.iam.gserviceaccount.com"
  }
}

variables {
  project_id           = "test-project"
  github_repository_id = "1111"
  github_owner_id      = "2222"
}

run "who_may_sign_in" {
  command = apply # the stand-in creates nothing; some names are known only after it

  assert {
    condition = google_iam_workload_identity_pool_provider.github.attribute_condition == join(" && ", [
      "assertion.repository_id == '1111'",
      "assertion.repository_owner_id == '2222'",
      "assertion.ref == 'refs/heads/main'",
      "assertion.event_name in ['push', 'workflow_dispatch']",
    ])
    error_message = "Only this repository, by number, only main, and never for a pull request."
  }

  assert {
    condition     = google_iam_workload_identity_pool_provider.github.oidc[0].issuer_uri == "https://token.actions.githubusercontent.com"
    error_message = "Only GitHub's own sign-in service is trusted."
  }

  assert {
    condition = (
      google_service_account_iam_member.github_acts_as_deployer.role == "roles/iam.workloadIdentityUser" &&
      google_service_account_iam_member.github_acts_as_deployer.service_account_id == google_service_account.deployer.name &&
      google_service_account_iam_member.github_acts_as_deployer.member ==
      "principalSet://iam.googleapis.com/projects/123456789/locations/global/workloadIdentityPools/github/attribute.repository_id/1111"
    )
    error_message = "Only this repository acts as sa-deployer."
  }
}

run "what_the_deployer_may_do" {
  command = apply

  assert {
    condition     = google_service_account.deployer.account_id == "sa-deployer"
    error_message = "The identity of LLD 4.10."
  }

  assert {
    condition = google_project_iam_custom_role.deployer.permissions == toset([
      "run.services.get", "run.services.list", "run.services.update",
      "run.workerpools.get", "run.workerpools.list", "run.workerpools.update",
      "run.jobs.get", "run.jobs.list", "run.jobs.update", "run.jobs.run",
      "run.revisions.get", "run.revisions.list",
      "run.executions.get", "run.operations.get",
    ])
    error_message = "Exactly the rights that the spike T003 proved to be enough."
  }

  assert {
    condition = (
      google_project_iam_member.deployer.role == google_project_iam_custom_role.deployer.name &&
      google_project_iam_member.deployer.member == "serviceAccount:${google_service_account.deployer.email}"
    )
    error_message = "On the project it has only our own role."
  }

  assert {
    condition = (
      google_artifact_registry_repository_iam_member.deployer_stores_images.role == "roles/artifactregistry.writer" &&
      google_artifact_registry_repository_iam_member.deployer_stores_images.repository == google_artifact_registry_repository.claims.name
    )
    error_message = "It writes to the one image store only."
  }

  assert {
    condition = (
      toset(keys(google_service_account_iam_member.deployer_uses_service)) ==
      toset(["web", "claims-api", "claims-worker", "adjudicator", "ai-pre-adjudication"]) &&
      alltrue([
        for name, grant in google_service_account_iam_member.deployer_uses_service :
        grant.role == "roles/iam.serviceAccountUser" &&
        grant.service_account_id == google_service_account.service[name].name
      ])
    )
    error_message = "It may deploy with the five service identities and no other."
  }
}

run "old_images_are_deleted" {
  command = plan

  assert {
    condition = [
      for policy in google_artifact_registry_repository.claims.cleanup_policies : policy.most_recent_versions[0].keep_count
      if policy.action == "KEEP"
    ] == [5]
    error_message = "The newest 5 images of each service are kept."
  }

  assert {
    condition = [
      for policy in google_artifact_registry_repository.claims.cleanup_policies : policy.condition[0].tag_state
      if policy.action == "DELETE"
    ] == ["ANY"]
    error_message = "All others are deleted; Google lets KEEP win over DELETE."
  }

  assert {
    condition     = google_artifact_registry_repository.claims.cleanup_policy_dry_run == false
    error_message = "The rule really deletes."
  }
}

run "a_name_instead_of_a_number_is_refused" {
  command = plan

  variables {
    github_repository_id = "somebody/repository"
    github_owner_id      = "somebody"
  }

  expect_failures = [var.github_repository_id, var.github_owner_id]
}
