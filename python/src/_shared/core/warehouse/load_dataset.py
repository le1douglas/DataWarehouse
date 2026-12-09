"""A file into the warehouse: a run of Airflow's DAG load_dataset, through its REST API, and the report it ends with.

What the webapps know of the warehouse, and nothing of the page that shows it:
- the run started with the dataset and the file, relative to the user files folder (load_dataset.py's params)
- waited for until it ends, success or failed: a refused load fails the run too
- its steps while it runs (load_step.py), from its tasks' states, read at each look at the run
- only starting it is final: a look at it that fails while Airflow is slow or restarting is tried again
- its report, the XCom return_value of report_failures (.scratch/report-failures/spec.md), as Airflow sent it
- no login: Airflow makes whoever reaches it admin (x-airflow-env in compose.yaml)
"""

import asyncio
import logging
import time
from collections.abc import Callable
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
# seconds between two looks at the run, and the most a run is waited for: queued behind another load included
POLL_INTERVAL = 2.0
WAIT_TIMEOUT = 600.0
# the reads of the report, once the run has ended
REPORT_TRIES = 3

logger = logging.getLogger(__name__)


async def load_file(
    dataset: str, path: Path, on_steps: Callable[[tuple[LoadStep, ...]], None] = lambda _: None
) -> dict | None:
    """Starts a run of load_dataset on the file at path, in the user files folder, waits for it to end, and returns
    its report. None when the run ended with no report: report_failures failed, Airflow's log says why.

    - on_steps: called with the load's steps each time one of them changes, the last time with the steps the run
      ended with

    - httpx.HTTPError: the run not started, as Airflow could not be reached or refused it, or a call after it that
      asking again does not mend: a 4xx, or the report not read after REPORT_TRIES
    - TimeoutError: the run had not ended after WAIT_TIMEOUT, failed looks at it included
    """
    async with httpx.AsyncClient(base_url=AIRFLOW_API_URL, timeout=30.0) as client:
        run_id = await _start_run(client, dataset, path.relative_to(USER_FILES_MOUNT).as_posix())
        await _wait_for_run(client, run_id, on_steps)
        return await _read_report(client, run_id)


def is_published(report: dict | None) -> bool:
    """Whether the report is of a load that reached silver and gold. No report: not known, so not published."""
    return report is not None and report["state"] == PUBLISHED_STATE


async def _start_run(client: httpx.AsyncClient, dataset: str, file_path: str) -> str:
    """The run's id. logical_date null: a run started by hand, like the Trigger button's."""
    response = await client.post(
        f"/dags/{DAG_ID}/dagRuns",
        json={"logical_date": None, "conf": {"dataset": dataset, "file_path": file_path}},
    )
    response.raise_for_status()
    return response.json()["dag_run_id"]


async def _wait_for_run(
    client: httpx.AsyncClient, run_id: str, on_steps: Callable[[tuple[LoadStep, ...]], None]
) -> None:
    """Looks at the run every POLL_INTERVAL until it ends: its state, then its tasks' states, read as the load's
    steps, sent to on_steps when they changed since the last look.

    - a look that fails and may pass (_is_transient) is not the run's end: looked at again, until WAIT_TIMEOUT
    - any other, such as a 404, raises at once
    """
    deadline = time.monotonic() + WAIT_TIMEOUT
    steps: tuple[LoadStep, ...] = ()
    while time.monotonic() < deadline:
        try:
            run_state = await _get_run_state(client, run_id)
            new_steps = read_load_steps(run_state, await _get_task_states(client, run_id))
            if new_steps != steps:
                steps = new_steps
                on_steps(steps)
            if run_state in FINISHED_STATES:
                return
        except httpx.HTTPError as error:
            if not _is_transient(error):
                raise
            logger.warning("run %s: its state not read, read again: %r", run_id, error)
        await asyncio.sleep(POLL_INTERVAL)
    raise TimeoutError(f"the run {run_id} had not ended after {WAIT_TIMEOUT:.0f} seconds")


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


async def _read_report(client: httpx.AsyncClient, run_id: str) -> dict | None:
    """The report of the run (_get_report), read again after a failure that may pass (_is_transient): REPORT_TRIES
    in all."""
    for _ in range(REPORT_TRIES - 1):
        try:
            return await _get_report(client, run_id)
        except httpx.HTTPError as error:
            if not _is_transient(error):
                raise
            logger.warning("run %s: its report not read, read again: %r", run_id, error)
        await asyncio.sleep(POLL_INTERVAL)
    return await _get_report(client, run_id)


async def _get_report(client: httpx.AsyncClient, run_id: str) -> dict | None:
    """The XCom return_value of report_failures. None when it has none: 404."""
    response = await client.get(
        f"/dags/{DAG_ID}/dagRuns/{run_id}/taskInstances/{REPORT_TASK_ID}/xcomEntries/return_value"
    )
    if response.status_code == httpx.codes.NOT_FOUND:
        return None
    response.raise_for_status()
    return response.json()["value"]


def _is_transient(error: httpx.HTTPError) -> bool:
    """Whether the failure may pass by asking again: Airflow not reached or too slow (a transport error), or a 5xx.
    A 4xx would come back the same."""
    if isinstance(error, httpx.TransportError):
        return True
    return isinstance(error, httpx.HTTPStatusError) and error.response.is_server_error
