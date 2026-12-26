WITH latest AS (
  SELECT
    RANK() OVER(ORDER BY tr.rating_linear DESC) AS rank,
    t.solver_id,
    tr._TYPE AS team_type,
    t.name,
    COALESCE(t.name_en, t.name) AS name_en,
    t.transfermarkt_id,
    l.name AS league_name,
    l.footystats_name AS league_name_en,
    l.transfermarkt_id AS league_transfermarkt_id,
    ROUND(tr.offence, 2) AS offence,
    ROUND(tr.defence, 2) AS defence,
    ROUND(tr.rating, 1) AS rating,
    tr._DATE_UNIX
  FROM `{project_id}.solver.team_ratings` tr
  JOIN `{project_id}.master.teams` t
    ON tr.id = t.solver_id AND tr._TYPE = t.type
  LEFT JOIN `{project_id}.master.leagues` l
    ON t.league_name = l.footystats_name
  WHERE tr._TYPE = @team_type
    AND t.in_team_rating
  QUALIFY ROW_NUMBER() OVER (PARTITION BY t.solver_id ORDER BY t.is_simulate DESC, t.footystats_id ASC) = 1
)

SELECT
  latest.rank,
  RANK() OVER(ORDER BY r7.rating_linear DESC) - latest.rank AS rank_7d_diff,
  latest.solver_id,
  latest.team_type,
  latest.name,
  latest.name_en,
  latest.transfermarkt_id,
  latest.league_name,
  latest.league_name_en,
  latest.league_transfermarkt_id,
  latest.offence,
  latest.defence,
  latest.rating,
  FORMAT_TIMESTAMP('%F %H:%M', TIMESTAMP_ADD(TIMESTAMP_SECONDS(latest._DATE_UNIX), INTERVAL 2 HOUR), 'Asia/Hong_Kong') AS updated_at
FROM latest
LEFT JOIN `{project_id}.solver.team_ratings_7d` r7
  ON latest.solver_id = r7.id AND latest.team_type = r7._TYPE
ORDER BY latest.rank
