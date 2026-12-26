variable "function_name" {
  type = string
}

variable "docker_repository" {
  type    = string
  default = null
}

variable "bucket_name" {
  type = string
}

variable "function_environment_variables" {
  type    = map(string)
  default = {}
}

variable "function_secret_environment_variables" {
  type    = list(string)
  default = []
}

variable "function_event_trigger_failure_policy" {
  type    = string
  default = "RETRY_POLICY_DO_NOT_RETRY"
}

variable "function_source_directory" {
  type = string
}

variable "shared_directory" {
  type    = string
  default = ""
}

variable "job_name" {
  type = string
}

variable "job_schedule" {
  type = string
}

variable "job_paused" {
  type    = bool
  default = false
}

variable "message_data" {
  type    = string
  default = "Hello World"
}

variable "topic_name" {
  type = string
}

variable "region" {
  type = string
}

variable "project_id" {
  type = string
}
