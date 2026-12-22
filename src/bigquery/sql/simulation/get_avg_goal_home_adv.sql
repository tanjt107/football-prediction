SELECT
    solver.avg_goal,
    solver.home_adv
FROM `${project_id}.solver.leagues_latest` solver
JOIN `${project_id}.master.leagues` master
  ON solver.division = master.division
  AND solver._TYPE = master.type
WHERE master.footystats_name = league