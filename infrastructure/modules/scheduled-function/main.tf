module "pubsub" {
  source = "../pubsub"

  topic      = var.topic_name
  project_id = var.project_id
}

resource "google_cloud_scheduler_job" "job" {
  name     = var.job_name
  schedule = var.job_schedule
  paused   = var.job_paused
  region   = var.region
  project  = var.project_id

  pubsub_target {
    topic_name = "projects/${var.project_id}/topics/${module.pubsub.topic}"
    data       = base64encode(var.message_data)
  }
}

module "function" {
  source = "../event-function"

  name                         = var.function_name
  docker_repository            = var.docker_repository
  bucket_name                  = var.bucket_name
  environment_variables        = var.function_environment_variables
  secret_environment_variables = var.function_secret_environment_variables
  event_type                   = "google.cloud.pubsub.topic.v1.messagePublished"
  topic_name                   = module.pubsub.id
  event_trigger_failure_policy = var.function_event_trigger_failure_policy
  source_directory             = var.function_source_directory
  shared_directory             = var.shared_directory
  region                       = var.region
  project_id                   = var.project_id
}
