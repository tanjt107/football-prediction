import json
import logging
import os

import functions_framework
from cloudevents.http.event import CloudEvent

from gcp import storage
from gcp.logging import setup_logging
from gcp.util import decode_message
from simulation import queries
from simulation.tournaments import Tournament

setup_logging()


@functions_framework.cloud_event
def main(cloud_event: CloudEvent):
    message = decode_message(cloud_event)
    league = message["footystats_name"]
    blob = storage.download_blob(
        blob_name=f"{league}.json", bucket_name=os.environ["INPUT_BUCKET_NAME"]
    )
    config = json.loads(blob)

    factors = queries.get_avg_goal_home_adv(league)
    avg_goal = float(factors["avg_goal"])
    home_adv = float(factors["home_adv"])
    rho = float(factors.get("rho") or 0.0)

    teams = queries.get_teams(league)
    matches = queries.get_matches(league, teams)
    groups = queries.get_groups(league, teams)

    for team_id, correction in config.get("corrections", {}).items():
        if int(team_id) in teams:
            teams[int(team_id)].set_correction(correction)

    n_sims = int(os.environ.get("NO_OF_SIMULATIONS", "10000"))
    logging.info("Simulating: %s (rho=%.4f, sims=%d)", league, rho, n_sims)
    tournament = Tournament(avg_goal, home_adv, teams, matches, groups, rho=rho)
    tournament.set_rounds(config["rounds"])
    tournament.simulate(no_of_simulations=n_sims)
    logging.info("Simulated: %s", league)

    storage.upload_json_to_bucket(
        tournament.result,
        blob_name="league.json",
        bucket_name=os.environ["RESULT_BUCKET_NAME"],
        hive_partitioning={
            "_LEAGUE": league,
            "_DATE_UNIX": message["latest_match_date"],
        },
    )
