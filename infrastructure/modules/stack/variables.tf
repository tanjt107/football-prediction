variable "environment" {
  type = string
}

variable "billing_account" {
  type = string
}

variable "region" {
  type    = string
  default = "asia-east2"
}

variable "root_path" {
  type    = string
  default = "../.."
}

variable "jobs_paused" {
  type    = bool
  default = false
}

variable "deletion_protection" {
  type    = bool
  default = true
}

variable "bucket_force_destroy" {
  type    = bool
  default = false
}
