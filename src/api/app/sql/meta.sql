SELECT
  FORMAT_TIMESTAMP('%F %H:%M', TIMESTAMP_ADD(TIMESTAMP_SECONDS(MAX(_DATE_UNIX)), INTERVAL 2 HOUR), 'Asia/Hong_Kong') AS last_updated
FROM `{project_id}.solver.leagues_latest`
