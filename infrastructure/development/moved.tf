moved {
  from = module.project
  to   = module.stack.module.project
}

moved {
  from = module.buckets
  to   = module.stack.module.buckets
}

moved {
  from = module.api-key
  to   = module.stack.module.api-key
}

moved {
  from = module.footystats-league-list-topic
  to   = module.stack.module.footystats-league-list-topic
}

moved {
  from = google_artifact_registry_repository.repository
  to   = module.stack.google_artifact_registry_repository.repository
}

moved {
  from = module.footystats-delta-load
  to   = module.stack.module.footystats-delta-load
}

moved {
  from = module.footystats-get-league-list
  to   = module.stack.module.footystats-get-league-list
}

moved {
  from = module.footystats-initial-load-matches
  to   = module.stack.module.footystats-initial-load-matches
}

moved {
  from = google_cloud_scheduler_job.footystats-initial-load-season
  to   = module.stack.google_cloud_scheduler_job.footystats-initial-load-season
}

moved {
  from = google_cloud_scheduler_job.footystats-initial-load-tables
  to   = module.stack.google_cloud_scheduler_job.footystats-initial-load-tables
}

moved {
  from = google_cloud_scheduler_job.footystats-initial-load-teams
  to   = module.stack.google_cloud_scheduler_job.footystats-initial-load-teams
}

moved {
  from = module.footystats-get-footystats
  to   = module.stack.module.footystats-get-footystats
}

moved {
  from = module.footystats-transform-matches
  to   = module.stack.module.footystats-transform-matches
}

moved {
  from = module.bigquery-footystats
  to   = module.stack.module.bigquery-footystats
}

moved {
  from = module.bigquery-manual
  to   = module.stack.module.bigquery-manual
}

moved {
  from = module.hkjc-get-odds
  to   = module.stack.module.hkjc-get-odds
}

moved {
  from = module.hkjc-get-team-list
  to   = module.stack.module.hkjc-get-team-list
}

moved {
  from = module.hkjc-get-results
  to   = module.stack.module.hkjc-get-results
}

moved {
  from = module.bigquery-hkjc
  to   = module.stack.module.bigquery-hkjc
}

moved {
  from = module.service-accounts
  to   = module.stack.module.service-accounts
}

moved {
  from = module.bigquery-master
  to   = module.stack.module.bigquery-master
}

moved {
  from = module.pubsub-solver
  to   = module.stack.module.pubsub-solver
}

moved {
  from = module.solver-publish-messages
  to   = module.stack.module.solver-publish-messages
}

moved {
  from = module.solver
  to   = module.stack.module.solver
}

moved {
  from = module.bigquery-solver
  to   = module.stack.module.bigquery-solver
}

moved {
  from = module.pubsub-simulate-tournament
  to   = module.stack.module.pubsub-simulate-tournament
}

moved {
  from = module.simulation-publish-message
  to   = module.stack.module.simulation-publish-message
}

moved {
  from = module.simulate-tournament
  to   = module.stack.module.simulate-tournament
}

moved {
  from = module.bigquery-simulation
  to   = module.stack.module.bigquery-simulation
}

moved {
  from = module.bigquery-functions
  to   = module.stack.module.bigquery-functions
}

moved {
  from = module.bigquery-operations
  to   = module.stack.module.bigquery-operations
}

moved {
  from = module.bigquery-outputs
  to   = module.stack.module.bigquery-outputs
}
