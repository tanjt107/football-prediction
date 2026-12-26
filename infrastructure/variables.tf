variable "environment" {
  description = "Environment suffix for the GCP project ID (e.g., 'prod')."
  type        = string
  default     = "prod"
}

variable "billing_account" {
  description = "The ID of the billing account to associate this project with."
  type        = string
}

variable "region" {
  description = "Region where resources are created."
  type        = string
  default     = "asia-east2"
}

variable "deploy_web_services" {
  description = "Enable deployment of Cloud Run API and Web services after pushing container images."
  type        = bool
  default     = false
}

variable "api_image" {
  description = "Optional custom image URI for football-api."
  type        = string
  default     = ""
}

variable "web_image" {
  description = "Optional custom image URI for football-web."
  type        = string
  default     = ""
}
