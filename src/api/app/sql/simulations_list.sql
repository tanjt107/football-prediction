SELECT
  sim._LEAGUE AS league_key,
  COALESCE(l.name, sim._LEAGUE) AS name,
  COALESCE(l.footystats_name, sim._LEAGUE) AS name_en,
  l.transfermarkt_id,
  CASE
    WHEN l.type = 'International' THEN 'international'
    WHEN l.is_league THEN 'league'
    ELSE 'cup'
  END AS category,
  FORMAT_TIMESTAMP('%F %H:%M', TIMESTAMP_ADD(TIMESTAMP_SECONDS(MAX(sim._DATE_UNIX)), INTERVAL 2 HOUR), 'Asia/Hong_Kong') AS updated_at
FROM `{project_id}.simulation.leagues_latest` sim
JOIN `{project_id}.master.leagues` l
  ON sim._LEAGUE = l.footystats_name
JOIN `{project_id}.footystats.seasons` s
  ON l.latest_season_id = s.id
WHERE l.is_simulate
  AND s.status != 'Completed'
GROUP BY 1, 2, 3, 4, 5
ORDER BY MIN(COALESCE(l.display_order, '99')), league_key
