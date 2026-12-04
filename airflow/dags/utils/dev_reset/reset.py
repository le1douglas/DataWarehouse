# a dev database brought back to no load, so the same file can be loaded again (dag clear_loads)
# - imported as utils.dev_reset.reset: the dags folder is on the python path
import os
from pathlib import Path

import psycopg

from utils.database import connect, read_query

# the queries, in sql/ next to this file
_CLEAR_LOADS = read_query(__file__, "clear_loads")

# dev's release (DBT_STATE_DIR is /dbt-state/<release>): the only one whose loads may be cleared
_DEV_RELEASE = "dev"


def clear_loads() -> None:
    # empties ctl_loads and silver, in one transaction
    # - raises outside dev: DBT_STATE_DIR is set on the scheduler only, which runs the task, so the check is here
    #   and not when the dag is parsed
    release = Path(os.environ["DBT_STATE_DIR"]).name
    if release != _DEV_RELEASE:
        raise RuntimeError(f"release {release}: loads are cleared only in {_DEV_RELEASE}")
    try:
        with connect() as connection:
            connection.execute(_CLEAR_LOADS)
    except psycopg.Error as error:
        print(f"ctl_loads and silver not cleared: {error}")
        raise
    print("ctl_loads and silver cleared: every file can be loaded again")
