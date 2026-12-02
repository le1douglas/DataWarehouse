# a load's state in dw_control.ctl_loads, written only by the load dag
# - imported as utils.ctl_loads: the dags folder is on the python path
# - landed, then accepted or refused, then published or failed
import os

import psycopg

# the state a load must be in to move to each state after landed
_PREVIOUS_STATE = {"accepted": "landed", "refused": "landed", "published": "accepted", "failed": "accepted"}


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


def record(load_id: str, state: str) -> int:
    # moves the load to state, only from the state before it (_PREVIOUS_STATE), returns the rows changed
    # - a retry finds the load in state already: it is written again, no error
    # - refused and failed find nothing to end when an earlier step ended the load or never landed it
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute(
            "update dw_control.ctl_loads set state = %s, updated_at = clock_timestamp()"
            " where load_id = %s and state in (%s, %s)",
            (state, load_id, _PREVIOUS_STATE[state], state),
        )
        print(f"load {load_id}: {cursor.rowcount} rows in ctl_loads moved to {state}")
        return cursor.rowcount


def record_required(load_id: str, state: str) -> None:
    # accepted and published follow a step that succeeded: the load is there, else a bug, not a state
    if (rows := record(load_id, state)) != 1:
        raise RuntimeError(f"load {load_id}: {rows} rows in ctl_loads to move to {state}, expected 1")


def insert_load(
    connection: psycopg.Connection,
    load_id: str,
    dataset: str,
    state: str,
    uri: str,
    content_hash: str,
    refusal_reason: str | None = None,
) -> None:
    # refusal_reason: only for a file ingest refused, read by ctl_failures__ingest
    connection.execute(
        "insert into dw_control.ctl_loads (load_id, dataset, state, uri, content_hash, refusal_reason)"
        " values (%s, %s, %s, %s, %s, %s)",
        (load_id, dataset, state, uri, content_hash, refusal_reason),
    )
