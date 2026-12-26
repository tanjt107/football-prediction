module "stack" {
  source = "../modules/stack"

  environment          = var.environment
  billing_account      = var.billing_account
  region               = var.region
  root_path            = "../.."
  jobs_paused          = true
  deletion_protection  = false
  bucket_force_destroy = true
  deploy_web_services  = var.deploy_web_services
  api_image            = var.api_image
  web_image            = var.web_image
}
