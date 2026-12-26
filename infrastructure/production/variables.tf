variable "environment" {
  description = "The environment to prepare (e.g., 'dev', 'prod')."
  type        = string
  default     = "dev"
}

variable "billing_account" {
  description = "The ID of the billing account to associate this project with"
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
