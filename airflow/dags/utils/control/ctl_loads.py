# a load's states in dw_control.ctl_loads, written only by the load dag
# - imported as utils.control.ctl_loads: the dags folder is on the python path
# - landed, then accepted or refused, then published or failed
# - refused_at_ingest instead of landed: a file ingest refused, never in bronze, its only row
# - append only: one row per state, the load's current state is its latest row (dw_control.ctl_loads__current)
# - each row has its state in words, state_description, for people (utils.control.load_descriptions)
import psycopg

from utils.control import load_descriptions
from utils.database import connect, read_query

# the state a load must be in to reach each state after landed
# - none follows refused_at_ingest: refused and failed find nothing to end
_PREVIOUS_STATE = {"accepted": "landed", "refused": "landed", "published": "accepted", "failed": "accepted"}

# the queries, in sql/ next to this file
_APPEND_STATE = read_query(__file__, "append_state")
_INSERT_LOAD = read_query(__file__, "insert_load")
_LOADS_NOT_FAILED = read_query(__file__, "loads_not_failed")


def record(load_id: str, state: str) -> None:
    # appends state to the load, only after the state before it (_PREVIOUS_STATE), with its description
    # - a retry finds the load in state already: nothing is written, no error
    # - refused and failed find nothing to end when an earlier step ended the load or never landed it
    # - accepted and published raise when the load is not in state after it
    with connect() as connection:
        parameters = {
            "load_id": load_id,
            "state": state,
            "previous_state": _PREVIOUS_STATE[state],
            "state_description": load_descriptions.describe(connection, load_id, state),
        }
        appended_rows, current_state = connection.execute(_APPEND_STATE, parameters).fetchone()
    print(f"load {load_id}: {appended_rows} rows appended to ctl_loads for {state}, now {current_state}")
    print(f"load {load_id}: {state}: {parameters['state_description']}")
    # accepted and published follow a step that succeeded: the load is there, else a bug, not a state
    if state in {"accepted", "published"} and current_state != state:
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
        _INSERT_LOAD,
        {
            "load_id": load_id,
            "dataset": dataset,
            "state": state,
            "uri": uri,
            "content_hash": content_hash,
            "state_description": state_description,
        },
    )


def read_loads_not_failed(connection: psycopg.Connection, content_hash: str) -> list[tuple[str, str]]:
    # the loads of a file, by its content_hash, that did not fail: (load_id, current state)
    return connection.execute(_LOADS_NOT_FAILED, {"content_hash": content_hash}).fetchall()
