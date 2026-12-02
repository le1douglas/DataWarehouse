# a load's states in dw_control.ctl_loads, written only by the load dag
# - imported as utils.ctl_loads: the dags folder is on the python path
# - landed, then accepted or refused, then published or failed
# - refused_at_ingest instead of landed: a file ingest refused, never in bronze, its only row
# - append only: one row per state, the load's current state is its latest row
import os

import psycopg

# the state a load must be in to reach each state after landed
# - none follows refused_at_ingest: refused and failed find nothing to end
_PREVIOUS_STATE = {"accepted": "landed", "refused": "landed", "published": "accepted", "failed": "accepted"}

# states that follow a step that succeeded: the load is there, else a bug, not a state
_REQUIRED_STATES = {"accepted", "published"}

# a row for the new state, only when the load's latest row is in the state before it
# - dataset, uri and content_hash: copied from the latest row
_APPEND_STATE = """
with
latest_state as (
    select
        ctl_loads.load_id,
        ctl_loads.dataset,
        ctl_loads.state,
        ctl_loads.uri,
        ctl_loads.content_hash
    from dw_control.ctl_loads
    where ctl_loads.load_id = %(load_id)s
    order by ctl_loads.recorded_at desc
    limit 1
)

insert into dw_control.ctl_loads (load_id, dataset, state, uri, content_hash)
select
    latest_state.load_id,
    latest_state.dataset,
    %(state)s,
    latest_state.uri,
    latest_state.content_hash
from latest_state
where latest_state.state = %(previous_state)s
"""

_CURRENT_STATE = """
select ctl_loads.state
from dw_control.ctl_loads
where ctl_loads.load_id = %(load_id)s
order by ctl_loads.recorded_at desc
limit 1
"""


def connect() -> psycopg.Connection:
    # dbt's connection (data_build_tool/profiles.yml), set on the scheduler (docker/compose.yaml)
    # - as a context manager it commits, or rolls back on an error, then closes
    return psycopg.connect(
        host=os.environ["DBT_HOST"],
        port=os.environ["DBT_PORT"],
        dbname=os.environ["DBT_DBNAME"],
        user=os.environ["DBT_USER"],
        password=os.environ["DBT_ENV_SECRET_PASSWORD"],
    )


def record(load_id: str, state: str) -> None:
    # appends state to the load, only after the state before it (_PREVIOUS_STATE)
    # - a retry finds the load in state already: nothing is written, no error
    # - refused and failed find nothing to end when an earlier step ended the load or never landed it
    # - accepted and published (_REQUIRED_STATES) raise when the load is not in state after it
    parameters = {"load_id": load_id, "state": state, "previous_state": _PREVIOUS_STATE[state]}
    with connect() as connection:
        rows = connection.execute(_APPEND_STATE, parameters).rowcount
        current = connection.execute(_CURRENT_STATE, parameters).fetchone()
    current_state = current[0] if current else None
    print(f"load {load_id}: {rows} rows appended to ctl_loads for {state}, now {current_state}")
    if state in _REQUIRED_STATES and current_state != state:
        raise RuntimeError(f"load {load_id}: in {current_state} after recording {state}, expected {state}")


def insert_load(
    connection: psycopg.Connection,
    load_id: str,
    dataset: str,
    state: str,
    uri: str,
    content_hash: str | None,
    refusal_reason: str | None = None,
) -> None:
    # the load's first row, landed or refused_at_ingest
    # - content_hash: none for a bad path, there is no file to hash
    # - refusal_reason: only for a file ingest refused, read by ctl_failures__ingest
    connection.execute(
        "insert into dw_control.ctl_loads (load_id, dataset, state, uri, content_hash, refusal_reason)"
        " values (%s, %s, %s, %s, %s, %s)",
        (load_id, dataset, state, uri, content_hash, refusal_reason),
    )
