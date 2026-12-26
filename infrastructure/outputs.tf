output "project_id" {
  value = module.project.project_id
}

output "web_artifact_registry" {
  value = local.web_registry
}

output "api_url" {
  value = try(module.cloud-run-api[0].uri, null)
}

output "web_url" {
  value = try(module.cloud-run-web[0].uri, null)
}
