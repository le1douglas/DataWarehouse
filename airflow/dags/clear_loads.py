# dev only, started by hand: every load forgotten, so the same file can be loaded again without conflicts
# - ctl_loads and silver emptied (utils/dev_reset/sql/clear_loads.sql): no file is refused as sent before, no row
#   replaces one in silver
# - bronze kept, append only. gold kept until the next publish rebuilds it from silver
# - never run it during a load: it empties what the load writes
# - refuses to run outside dev (utils.dev_reset.reset)
from datetime import datetime

from airflow.sdk import dag, task
from utils.dev_reset import reset


@dag(
    dag_id="clear_loads",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    # a truncate either runs or fails: nothing to retry
    default_args={"retries": 0},
    tags=["dev"],
)
def clear_loads():
    @task
    def clear() -> None:
        reset.clear_loads()

    clear()


clear_loads()
