WITH hkjc AS (
  SELECT
    CAST(odds.id AS STRING) AS match_id,
    odds.kick_off_time,
    COALESCE(leagues.name, odds.tournament_name) AS league_name,
    COALESCE(leagues.footystats_name, odds.tournament_name) AS league_name_en,
    leagues.division AS league_division,
    COALESCE(leagues.type, 'Club') AS league_type,
    leagues.transfermarkt_id AS league_transfermarkt_id,
    COALESCE(leagues.display_order, '31') AS display_order,
    home_teams.solver_id AS home_solver_id,
    home_teams.transfermarkt_id AS home_transfermarkt_id,
    COALESCE(home_teams.type, 'Club') AS home_type,
    COALESCE(home_teams.name, odds.home_name) AS home_name,
    COALESCE(home_teams.name_en, home_teams.name, odds.home_name) AS home_name_en,
    away_teams.solver_id AS away_solver_id,
    away_teams.transfermarkt_id AS away_transfermarkt_id,
    COALESCE(away_teams.type, 'Club') AS away_type,
    COALESCE(away_teams.name, odds.away_name) AS away_name,
    COALESCE(away_teams.name_en, away_teams.name, odds.away_name) AS away_name_en,
    odds.home_adv,
    odds.HAD_H,
    odds.HAD_D,
    odds.HAD_A,
    odds.update_at
  FROM `{project_id}.hkjc.odds_today` odds
  LEFT JOIN `{project_id}.master.teams` home_teams ON odds.home_id = home_teams.hkjc_id
  LEFT JOIN `{project_id}.master.teams` away_teams ON odds.away_id = away_teams.hkjc_id
  LEFT JOIN `{project_id}.master.leagues` leagues ON odds.tournament_id = leagues.hkjc_id
),

footystats AS (
  SELECT
    CAST(matches.id AS STRING) AS match_id,
    TIMESTAMP_SECONDS(matches.date_unix) AS kick_off_time,
    leagues.name AS league_name,
    leagues.footystats_name AS league_name_en,
    leagues.division AS league_division,
    leagues.type AS league_type,
    leagues.transfermarkt_id AS league_transfermarkt_id,
    CASE
      WHEN home_teams.country = 'Hong Kong' OR away_teams.country = 'Hong Kong' THEN '00'
      ELSE leagues.display_order
    END AS display_order,
    home_teams.solver_id AS home_solver_id,
    home_teams.transfermarkt_id AS home_transfermarkt_id,
    home_teams.type AS home_type,
    home_teams.name AS home_name,
    COALESCE(home_teams.name_en, home_teams.name) AS home_name_en,
    away_teams.solver_id AS away_solver_id,
    away_teams.transfermarkt_id AS away_transfermarkt_id,
    away_teams.type AS away_type,
    away_teams.name AS away_name,
    COALESCE(away_teams.name_en, away_teams.name) AS away_name_en,
    1 - COALESCE(matches.no_home_away, 0) AS home_adv,
    CAST(NULL AS FLOAT64) AS HAD_H,
    CAST(NULL AS FLOAT64) AS HAD_D,
    CAST(NULL AS FLOAT64) AS HAD_A,
    CAST(NULL AS TIMESTAMP) AS update_at
  FROM `{project_id}.footystats.matches` matches
  JOIN `{project_id}.master.teams` home_teams ON matches.homeID = home_teams.footystats_id
  JOIN `{project_id}.master.teams` away_teams ON matches.awayID = away_teams.footystats_id
  JOIN `{project_id}.master.leagues` leagues ON matches._NAME = leagues.footystats_name
  WHERE matches.status = 'incomplete'
    AND matches.date_unix <= UNIX_SECONDS(TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 3 DAY))
    AND (home_teams.country = 'Hong Kong' OR away_teams.country = 'Hong Kong' OR leagues.is_manual)
),

matches AS (
  SELECT * FROM hkjc
  UNION ALL
  SELECT * FROM footystats
),

exp_goals AS (
  SELECT
    m.match_id,
    EXP(GREATEST(LEAST(ll.avg_goal + ll.home_adv * m.home_adv + hs.offence + asolv.defence, 2.5), -3.0)) AS home_exp,
    EXP(GREATEST(LEAST(ll.avg_goal - ll.home_adv * m.home_adv + asolv.offence + hs.defence, 2.5), -3.0)) AS away_exp,
    COALESCE(ll.rho, 0.0) AS rho
  FROM matches m
  JOIN `{project_id}.solver.teams_latest` hs ON m.home_solver_id = hs.id AND m.home_type = hs._TYPE
  JOIN `{project_id}.solver.teams_latest` asolv ON m.away_solver_id = asolv.id AND m.away_type = asolv._TYPE
  JOIN `{project_id}.solver.leagues_latest` ll ON m.league_division = ll.division AND m.league_type = ll._TYPE
),

probs AS (
  SELECT
    match_id,
    home_exp,
    away_exp,
    `{project_id}.functions.matchProbs`(home_exp, away_exp, '0', rho) AS had_probs
  FROM exp_goals
)

SELECT
  m.match_id,
  FORMAT_TIMESTAMP('%F %H:%M', m.kick_off_time, 'Asia/Hong_Kong') AS kick_off_time,
  m.league_name,
  m.league_name_en,
  m.league_transfermarkt_id,
  m.home_name,
  m.home_name_en,
  m.home_transfermarkt_id,
  m.away_name,
  m.away_name_en,
  m.away_transfermarkt_id,
  ROUND(hr.rating, 1) AS home_rating,
  ROUND(ar.rating, 1) AS away_rating,
  ROUND(p.home_exp, 2) AS home_exp,
  ROUND(p.away_exp, 2) AS away_exp,
  ROUND(p.had_probs[SAFE_OFFSET(0)], 4) AS prob_home,
  ROUND(p.had_probs[SAFE_OFFSET(1)], 4) AS prob_draw,
  ROUND(p.had_probs[SAFE_OFFSET(2)], 4) AS prob_away,
  m.HAD_H AS hkjc_home,
  m.HAD_D AS hkjc_draw,
  m.HAD_A AS hkjc_away,
  m.home_adv = 0 AS is_neutral,
  FORMAT_TIMESTAMP('%F %H:%M', m.update_at, 'Asia/Hong_Kong') AS update_at
FROM matches m
LEFT JOIN `{project_id}.solver.team_ratings` hr ON m.home_solver_id = hr.id AND m.home_type = hr._TYPE
LEFT JOIN `{project_id}.solver.team_ratings` ar ON m.away_solver_id = ar.id AND m.away_type = ar._TYPE
LEFT JOIN probs p USING (match_id)
ORDER BY m.display_order, m.kick_off_time, m.match_id
