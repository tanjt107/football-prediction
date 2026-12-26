SELECT
    solver.avg_goal,
    solver.home_adv,
    COALESCE(solver.rho, 0.0) AS rho
FROM `${project_id}.solver.leagues_latest` solver
JOIN `${project_id}.master.leagues` master
  ON solver.division = master.division
  AND solver._TYPE = master.type
WHERE master.footystats_name = league