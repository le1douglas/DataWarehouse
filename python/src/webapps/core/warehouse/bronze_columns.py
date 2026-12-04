"""The columns of a bronze table, in its order: the columns of the file a webapp writes for it. Read once, when the app
starts, from a run of Airflow's DAG get_bronze_columns, through its REST API.

- read_at_start: one run started and waited for, before ui.run. Any call that fails, the run failing, or no end by
  START_TIMEOUT stops the app's start
- no retries here: they are the DAG's, and compose starts the app once Airflow is healthy
- kept in an environment variable of the app's process: the reload process of ui.run, started after, inherits it. A
  reload reads them again only with a restart
- get: the columns kept, read by the pages
- no login: Airflow makes whoever reaches it admin (x-airflow-env in compose.yaml)
"""

import json
import logging
import os
import time

import httpx

from webapps.settings import AIRFLOW_API_URL

DAG_ID = "get_bronze_columns"
# the task whose XCom return_value is the columns
COLUMNS_TASK_ID = "get_columns"
# the states a run ends in
FINISHED_STATES = ("success", "failed")
# seconds between two looks at the run, and the most the start waits for its end: the DAG's retries included
POLL_INTERVAL = 2.0
START_TIMEOUT = 300.0

logger = logging.getLogger(__name__)


def read_at_start(dataset: str) -> None:
    """Reads the columns of brnz_<dataset> from Airflow and keeps them for get.

    - RuntimeError: the run failed, such as for a dataset with no bronze table
    - TimeoutError: the run had not ended after START_TIMEOUT
    - httpx.HTTPError: a call failed, as Airflow could not be reached or refused it
    """
    deadline = time.monotonic() + START_TIMEOUT
    with httpx.Client(base_url=AIRFLOW_API_URL, timeout=30.0) as client:
        run_id = _start_run(client, dataset)
        while not _has_ended(client, run_id):
            if time.monotonic() + POLL_INTERVAL > deadline:
                raise TimeoutError(f"the run {run_id} of {DAG_ID} had not ended after {START_TIMEOUT:.0f} seconds")
            time.sleep(POLL_INTERVAL)
        columns = _get_columns(client, run_id)
    logger.info("brnz_%s: %s", dataset, ", ".join(columns))
    os.environ[_get_variable(dataset)] = json.dumps(columns)


def get(dataset: str) -> tuple[str, ...]:
    """The columns of brnz_<dataset>, as read_at_start kept them. KeyError: not read at start."""
    return tuple(json.loads(os.environ[_get_variable(dataset)]))


def _get_variable(dataset: str) -> str:
    return f"BRONZE_COLUMNS_{dataset.upper()}"


def _start_run(client: httpx.Client, dataset: str) -> str:
    """The run's id. logical_date null: a run started by hand, like the Trigger button's."""
    response = client.post(f"/dags/{DAG_ID}/dagRuns", json={"logical_date": None, "conf": {"dataset": dataset}})
    response.raise_for_status()
    return response.json()["dag_run_id"]


def _has_ended(client: httpx.Client, run_id: str) -> bool:
    """Whether the run has ended. RuntimeError: it failed, its log in Airflow says why."""
    response = client.get(f"/dags/{DAG_ID}/dagRuns/{run_id}")
    response.raise_for_status()
    state = response.json()["state"]
    if state == "failed":
        raise RuntimeError(f"the run {run_id} of {DAG_ID} failed: its log in Airflow says why")
    return state in FINISHED_STATES


def _get_columns(client: httpx.Client, run_id: str) -> list[str]:
    """The XCom return_value of get_columns."""
    response = client.get(f"/dags/{DAG_ID}/dagRuns/{run_id}/taskInstances/{COLUMNS_TASK_ID}/xcomEntries/return_value")
    response.raise_for_status()
    return response.json()["value"]
