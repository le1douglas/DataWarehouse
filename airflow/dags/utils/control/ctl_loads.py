# a load's states in dw_control.ctl_loads, written only by the load dag
# - imported as utils.control.ctl_loads: the dags folder is on the python path
# - landed, then accepted or refused, then published or failed
# - refused_at_ingest instead of landed: a file ingest refused, never in bronze, its only row
# - append only: one row per state, the load's current state is its latest row
# - each row has its state in words, state_description, for people (utils.control.load_descriptions)
import psycopg

from utils.control import load_descriptions
from utils.database.connection import connect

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

insert into dw_control.ctl_loads (load_id, dataset, state, uri, content_hash, state_description)
select
    latest_state.load_id,
    latest_state.dataset,
    %(state)s,
    latest_state.uri,
    latest_state.content_hash,
    %(state_description)s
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

# the loads of a file that did not fail, with their current state: each load's latest row
_LOADS_NOT_FAILED = """
with
current_states as (
    select distinct on (ctl_loads.load_id)
        ctl_loads.load_id,
        ctl_loads.state
    from dw_control.ctl_loads
    where ctl_loads.content_hash = %(content_hash)s
    order by ctl_loads.load_id, ctl_loads.recorded_at desc
)

select
    current_states.load_id::text,
    current_states.state
from current_states
where current_states.state != 'failed'
"""


def record(load_id: str, state: str) -> None:
    # appends state to the load, only after the state before it (_PREVIOUS_STATE), with its description
    # - a retry finds the load in state already: nothing is written, no error
    # - refused and failed find nothing to end when an earlier step ended the load or never landed it
    # - accepted and published (_REQUIRED_STATES) raise when the load is not in state after it
    with connect() as connection:
        parameters = {
            "load_id": load_id,
            "state": state,
            "previous_state": _PREVIOUS_STATE[state],
            "state_description": load_descriptions.describe(connection, load_id, state),
        }
        rows = connection.execute(_APPEND_STATE, parameters).rowcount
        current = connection.execute(_CURRENT_STATE, parameters).fetchone()
    current_state = current[0] if current else None
    print(f"load {load_id}: {rows} rows appended to ctl_loads for {state}, now {current_state}")
    print(f"load {load_id}: {state}: {parameters['state_description']}")
    if state in _REQUIRED_STATES and current_state != state:
        raise RuntimeError(f"load {load_id}: in {current_state} after recording {state}, expected {state}")


def insert_load(
    connection: psycopg.Connection,
    load_id: str,
    dataset: str,
    state: str,
    uri: str,
    content_hash: str | None,
    state_description: str,
) -> None:
    # the load's first row, landed or refused_at_ingest
    # - content_hash: none for a bad path, there is no file to hash
    # - state_description: the rows landed, or why ingest refused the file
    connection.execute(
        "insert into dw_control.ctl_loads (load_id, dataset, state, uri, content_hash, state_description)"
        " values (%s, %s, %s, %s, %s, %s)",
        (load_id, dataset, state, uri, content_hash, state_description),
    )


def loads_not_failed(connection: psycopg.Connection, content_hash: str) -> list[tuple[str, str]]:
    # the loads of a file, by its content_hash, that did not fail: (load_id, current state)
    return connection.execute(_LOADS_NOT_FAILED, {"content_hash": content_hash}).fetchall()
