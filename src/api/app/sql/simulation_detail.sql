SELECT
  sim.team AS team_id,
  COALESCE(t.name, CAST(sim.team AS STRING)) AS name,
  COALESCE(t.name_en, t.name, CAST(sim.team AS STRING)) AS name_en,
  t.transfermarkt_id,
  sim.group AS group_name,
  ROUND(tr.rating, 1) AS rating,
  ROUND(tr.offence, 2) AS offence,
  ROUND(tr.defence, 2) AS defence,
  sim.table,
  sim.positions,
  sim.rounds
FROM `{project_id}.simulation.leagues_latest` sim
LEFT JOIN `{project_id}.master.teams` t ON sim.team = t.footystats_id
LEFT JOIN `{project_id}.solver.team_ratings` tr
  ON t.solver_id = tr.id AND t.type = tr._TYPE
WHERE sim._LEAGUE = @league_key
