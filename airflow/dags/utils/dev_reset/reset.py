# a dev database brought back to no load (dag clear_loads), or to new (dag reset_database)
# - imported as utils.dev_reset.reset: the dags folder is on the python path
import os
from pathlib import Path

import psycopg
from psycopg import sql

from utils.database import connect, read_query

# the queries, in sql/ next to this file
_CLEAR_LOADS = read_query(__file__, "clear_loads")
_DROP_DATABASE = read_query(__file__, "drop_database")
_CREATE_DATABASE = read_query(__file__, "create_database")

# dev's release (DBT_STATE_DIR is /dbt-state/<release>): the only one whose loads may be cleared or database reset
_DEV_RELEASE = "dev"

# the ddl of bronze and dw_control, which postgres-init runs on every up (docker/compose.yaml)
# - from the repo, mounted in dev: prod's image has no postgres/ folder, and refuses the reset anyway
_DDL = Path("/usr/app/postgres/01_create_schemas_and_tables.sql")


def assert_dev(action: str) -> None:
    # raises outside dev: DBT_STATE_DIR is set on the scheduler only, which runs the task, so the check is in the task
    # and not when the dag is parsed
    # action: what is refused, for the message, such as "loads are cleared"
    release = Path(os.environ["DBT_STATE_DIR"]).name
    if release != _DEV_RELEASE:
        raise RuntimeError(f"release {release}: {action} only in {_DEV_RELEASE}")


def clear_loads() -> None:
    # empties ctl_loads and silver, in one transaction
    assert_dev("loads are cleared")
    try:
        with connect() as connection:
            connection.execute(_CLEAR_LOADS)
    except psycopg.Error as error:
        print(f"ctl_loads and silver not cleared: {error}")
        raise
    print("ctl_loads and silver cleared: every file can be loaded again")


def reset_database() -> None:
    # the warehouse dropped and created again, empty, then its ddl: bronze and dw_control
    # - on the postgres database, in autocommit: a database is dropped and created outside a transaction
    # - with (force): every connection to the warehouse is closed first, excel's and vs code's too
    # - the ddl in autocommit too: it has its own begin and commit
    assert_dev("the database is reset")
    database = sql.Identifier(os.environ["DBT_DBNAME"])
    try:
        with connect("postgres", autocommit=True) as connection:
            connection.execute(sql.SQL(_DROP_DATABASE).format(database=database))
            connection.execute(sql.SQL(_CREATE_DATABASE).format(database=database))
        with connect(autocommit=True) as connection:
            connection.execute(_DDL.read_text(encoding="utf-8"))
    except psycopg.Error as error:
        print(f"{os.environ['DBT_DBNAME']} not reset: {error}")
        raise
    print(f"{os.environ['DBT_DBNAME']} dropped and created again, with bronze and dw_control")
