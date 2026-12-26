WITH rho_by_type AS (
  SELECT _TYPE, AVG(COALESCE(rho, 0.0)) AS rho
  FROM solver.leagues_latest
  GROUP BY _TYPE
),

match_probs AS (
  SELECT
    teams.id,
    teams._TYPE,
    1.37 * EXP(GREATEST(LEAST(teams.offence, 2.5), -3.0)) AS offence,
    1.37 * EXP(GREATEST(LEAST(teams.defence, 2.5), -3.0)) AS defence,
    functions.matchProbs(
      1.37 * EXP(GREATEST(LEAST(teams.offence, 2.5), -3.0)),
      1.37 * EXP(GREATEST(LEAST(teams.defence, 2.5), -3.0)),
      '0',
      COALESCE(rho_by_type.rho, 0.0)
    ) AS had_probs,
    teams.offence - teams.defence AS rating_linear,
    teams._DATE_UNIX
  FROM solver.teams_latest teams
  LEFT JOIN rho_by_type USING (_TYPE)
)

SELECT
  id,
  _TYPE,
  offence,
  defence,
  (had_probs[0] * 3 + had_probs[1]) / 3 * 100 AS rating,
  rating_linear,
  _DATE_UNIX
FROM match_probs
