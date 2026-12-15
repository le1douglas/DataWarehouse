"""A file into the warehouse: a run of Airflow's DAG load_dataset, through its REST API, and the report it ends with.

What the webapps know of the warehouse, and nothing of the page that shows it:
- the run started with the dataset and the file, relative to the user files folder (load_dataset.py's params)
- the run only in Airflow, nothing kept here: a file's latest run found by its path (find_latest_run)
- one call each, no waiting: whoever shows the run looks at it as often as it likes (read_progress), then reads its
  report once it has ended (read_report)
- its steps (load_step.py), from its tasks' states, read at each look at the run
- its report, the XCom return_value of report_failures (.scratch/report-failures/spec.md), as Airflow sent it
- no login: Airflow makes whoever reaches it admin (x-airflow-env in compose.yaml)
"""

import asyncio
import logging
from pathlib import Path

import httpx

from _shared.core.warehouse.load_step import LoadStep, read_load_steps
from _shared.settings import AIRFLOW_API_URL, USER_FILES_MOUNT

DAG_ID = "load_dataset"
# the task whose XCom return_value is the load's report
REPORT_TASK_ID = "report_failures"
# the states a run ends in
FINISHED_STATES = ("success", "failed")
# the state of a load that reached silver and gold (dw_control.ctl_loads)
PUBLISHED_STATE = "published"
# seconds between two looks at a run
POLL_INTERVAL = 2.0
# the reads of the report, once the run has ended
REPORT_TRIES = 3
# seconds each call waits for Airflow's answer
CALL_TIMEOUT = 30.0

logger = logging.getLogger(__name__)


async def start_run(dataset: str, path: Path) -> str:
    """Starts a run of load_dataset on the file at path, in the user files folder, and returns its id. logical_date
    null: a run started by hand, like the Trigger button's.

    - httpx.HTTPError: not started, as Airflow could not be reached or refused it
    """
    async with _make_client() as client:
        response = await client.post(
            f"/dags/{DAG_ID}/dagRuns",
            json={"logical_date": None, "conf": {"dataset": dataset, "file_path": _get_file_path(path)}},
        )
    response.raise_for_status()
    return response.json()["dag_run_id"]


async def find_latest_run(path: Path) -> tuple[str, str] | None:
    """The id and the state of the latest run of the file at path, in the user files folder, whatever its state,
    queued included. None when the file has none.

    - found by its conf (conf_contains), a substring: the file's path, which no other file's contains, as the day
      comes after the dataset's folder
    - httpx.HTTPError: Airflow could not be reached or refused the call
    """
    async with _make_client() as client:
        response = await client.get(
            f"/dags/{DAG_ID}/dagRuns",
            params={"conf_contains": _get_file_path(path), "order_by": "-run_after", "limit": 1},
        )
    response.raise_for_status()
    runs = response.json()["dag_runs"]
    if not runs:
        return None
    return runs[0]["dag_run_id"], runs[0]["state"]


async def read_progress(run_id: str) -> tuple[str, tuple[LoadStep, ...]]:
    """One look at the run: its state, and the load's steps, in order, read from its tasks' states.

    - httpx.HTTPError: Airflow could not be reached or refused the call
    """
    async with _make_client() as client:
        run_state = await _get_run_state(client, run_id)
        task_states = await _get_task_states(client, run_id)
    return run_state, read_load_steps(run_state, task_states)


async def read_report(run_id: str) -> dict | None:
    """The report of a run that has ended, read again after a failure that may pass (is_transient): REPORT_TRIES in
    all. None when the run ended with no report: report_failures failed, Airflow's log says why.

    - httpx.HTTPError: not read, a 4xx, or still failing after REPORT_TRIES
    """
    async with _make_client() as client:
        for _ in range(REPORT_TRIES - 1):
            try:
                return await _get_report(client, run_id)
            except httpx.HTTPError as error:
                if not is_transient(error):
                    raise
                logger.warning("run %s: its report not read, read again: %r", run_id, error)
            await asyncio.sleep(POLL_INTERVAL)
        return await _get_report(client, run_id)


def has_ended(run_state: str) -> bool:
    """Whether a run in the state has ended, success or failed: a refused load fails the run too."""
    return run_state in FINISHED_STATES


def is_published(report: dict | None) -> bool:
    """Whether the report is of a load that reached silver and gold. No report: not known, so not published."""
    return report is not None and report["state"] == PUBLISHED_STATE


def is_transient(error: httpx.HTTPError) -> bool:
    """Whether the failure may pass by asking again: Airflow not reached or too slow (a transport error), or a 5xx.
    A 4xx would come back the same."""
    if isinstance(error, httpx.TransportError):
        return True
    return isinstance(error, httpx.HTTPStatusError) and error.response.is_server_error


def _make_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=AIRFLOW_API_URL, timeout=CALL_TIMEOUT)


def _get_file_path(path: Path) -> str:
    """The file's path as the run's conf has it: relative to the user files folder, such as
    grosens_readings/2026-12-15-grosens.csv."""
    return path.relative_to(USER_FILES_MOUNT).as_posix()


async def _get_run_state(client: httpx.AsyncClient, run_id: str) -> str:
    """The run's state, such as queued, running or success."""
    response = await client.get(f"/dags/{DAG_ID}/dagRuns/{run_id}")
    response.raise_for_status()
    return response.json()["state"]


async def _get_task_states(client: httpx.AsyncClient, run_id: str) -> dict[str, str | None]:
    """The state of each task of the run, by its task id: none for a task not scheduled yet.

    - one page: load_dataset has fewer tasks than the API's default limit
    """
    response = await client.get(f"/dags/{DAG_ID}/dagRuns/{run_id}/taskInstances")
    response.raise_for_status()
    return {task["task_id"]: task["state"] for task in response.json()["task_instances"]}


async def _get_report(client: httpx.AsyncClient, run_id: str) -> dict | None:
    """The XCom return_value of report_failures. None when it has none: 404."""
    response = await client.get(
        f"/dags/{DAG_ID}/dagRuns/{run_id}/taskInstances/{REPORT_TASK_ID}/xcomEntries/return_value"
    )
    if response.status_code == httpx.codes.NOT_FOUND:
        return None
    response.raise_for_status()
    return response.json()["value"]
