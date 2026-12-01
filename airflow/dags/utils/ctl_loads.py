# a load's state in dw_control.ctl_loads, written only by the load dag
# - imported as utils.ctl_loads: the dags folder is on the python path
# - landed, then accepted or refused, then published or failed
import os

import psycopg

# a load in one of these states is in staging
_OPEN_STATES = ["landed", "accepted"]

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


def check_no_open_load(connection: psycopg.Connection, source: str) -> None:
    # a load left open by an outage would sit in staging next to the new one, and the audit would judge both
    # - silver would take both once the new one is accepted (select_accepted_loads)
    # - a person ends it in ctl_loads (refused or failed), then the file is sent again
    rows = connection.execute(
        "select load_id::text, state from dw_control.ctl_loads where source = %s and state = any(%s) order by load_id",
        (source, _OPEN_STATES),
    ).fetchall()
    if rows:
        listed = ", ".join(f"{load_id} ({state})" for load_id, state in rows)
        raise RuntimeError(f"{source} has an open load, end it in dw_control.ctl_loads first: {listed}")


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
    connection: psycopg.Connection, load_id: str, source: str, state: str, uri: str, content_hash: str
) -> None:
    connection.execute(
        "insert into dw_control.ctl_loads (load_id, source, state, uri, content_hash) values (%s, %s, %s, %s, %s)",
        (load_id, source, state, uri, content_hash),
    )
