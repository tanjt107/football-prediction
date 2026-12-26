variable "environment" {
  default     = "dev"
  type        = string
  description = "The environment to prepare (e.g., 'dev', 'prod')."
}

variable "billing_account" {
  type        = string
  description = "The ID of the billing account to associate this project with"
}

variable "region" {
  default     = "asia-east2"
  type        = string
  description = "Region where resources are created."
}

variable "deploy_web_services" {
  default     = false
  type        = bool
  description = "Enable deployment of Cloud Run API and Web services after pushing container images."
}

variable "api_image" {
  default     = ""
  type        = string
  description = "Optional custom image URI for football-api."
}

variable "web_image" {
  default     = ""
  type        = string
  description = "Optional custom image URI for football-web."
}
