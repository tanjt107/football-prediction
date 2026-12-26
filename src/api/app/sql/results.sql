WITH raw_matches AS (
  SELECT
    CAST(matches.id AS STRING) AS match_id,
    matches.date_unix,
    leagues.display_order,
    leagues.name AS league_name,
    leagues.footystats_name AS league_name_en,
    leagues.transfermarkt_id AS league_transfermarkt_id,
    home_teams.name AS home_name,
    COALESCE(home_teams.name_en, home_teams.name) AS home_name_en,
    home_teams.transfermarkt_id AS home_transfermarkt_id,
    away_teams.name AS away_name,
    COALESCE(away_teams.name_en, away_teams.name) AS away_name_en,
    away_teams.transfermarkt_id AS away_transfermarkt_id,
    matches.homeGoalCount AS home_goals,
    matches.awayGoalCount AS away_goals,
    transformed.home_adj,
    transformed.away_adj,
    CASE WHEN matches.team_a_xg > 0 THEN matches.team_a_xg END AS home_xg,
    CASE WHEN matches.team_b_xg > 0 THEN matches.team_b_xg END AS away_xg,
    EXP(GREATEST(LEAST(ls.avg_goal + ls.home_adv * (1 - COALESCE(matches.no_home_away, 0)) + hs.offence + asolv.defence, 2.5), -3.0)) AS home_exp,
    EXP(GREATEST(LEAST(ls.avg_goal - ls.home_adv * (1 - COALESCE(matches.no_home_away, 0)) + asolv.offence + hs.defence, 2.5), -3.0)) AS away_exp,
    COALESCE(ls.rho, 0.0) AS rho
  FROM `{project_id}.footystats.matches` matches
  JOIN `{project_id}.footystats.matches_transformed` transformed USING (id)
  JOIN `{project_id}.master.teams` home_teams ON matches.homeID = home_teams.footystats_id
  JOIN `{project_id}.master.teams` away_teams ON matches.awayID = away_teams.footystats_id
  JOIN `{project_id}.master.leagues` leagues ON matches._NAME = leagues.footystats_name
  JOIN `{project_id}.solver.leagues` ls
    ON ls._DATE_UNIX < matches.date_unix
    AND leagues.type = ls._TYPE
    AND leagues.division = ls.division
  JOIN `{project_id}.solver.teams` hs
    ON ls._DATE_UNIX = hs._DATE_UNIX
    AND ls._TYPE = hs._TYPE
    AND home_teams.solver_id = hs.id
  JOIN `{project_id}.solver.teams` asolv
    ON ls._DATE_UNIX = asolv._DATE_UNIX
    AND ls._TYPE = asolv._TYPE
    AND away_teams.solver_id = asolv.id
  WHERE matches.status = 'complete'
    AND matches.date_unix >= UNIX_SECONDS(TIMESTAMP(@start_date, 'Asia/Hong_Kong'))
    AND matches.date_unix < UNIX_SECONDS(TIMESTAMP_ADD(TIMESTAMP(@end_date, 'Asia/Hong_Kong'), INTERVAL 1 DAY))
    AND (home_teams.is_simulate OR away_teams.is_simulate OR leagues.is_simulate
         OR home_teams.country = 'Hong Kong' OR away_teams.country = 'Hong Kong' OR leagues.is_manual)
  QUALIFY ROW_NUMBER() OVER (PARTITION BY matches.id ORDER BY ls._DATE_UNIX DESC) = 1
  ORDER BY matches.date_unix DESC
  LIMIT 200
),

probs AS (
  SELECT
    *,
    `{project_id}.functions.matchProbs`(home_exp, away_exp, '0', rho) AS had_probs
  FROM raw_matches
)

SELECT
  match_id,
  FORMAT_TIMESTAMP('%F %H:%M', TIMESTAMP_SECONDS(date_unix), 'Asia/Hong_Kong') AS match_date,
  league_name,
  league_name_en,
  league_transfermarkt_id,
  home_name,
  home_name_en,
  home_transfermarkt_id,
  away_name,
  away_name_en,
  away_transfermarkt_id,
  ROUND(had_probs[SAFE_OFFSET(0)], 4) AS prob_home,
  ROUND(had_probs[SAFE_OFFSET(1)], 4) AS prob_draw,
  ROUND(had_probs[SAFE_OFFSET(2)], 4) AS prob_away,
  home_goals,
  away_goals,
  ROUND(home_adj, 2) AS home_adj,
  ROUND(away_adj, 2) AS away_adj,
  ROUND(home_xg, 2) AS home_xg,
  ROUND(away_xg, 2) AS away_xg
FROM probs
ORDER BY date_unix DESC, display_order
