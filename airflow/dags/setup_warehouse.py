# every relation of the warehouse built: started by the setup scripts after up (docker/setup/setup_common.ps1), and
# by hand after a seed or a model changes
# - the setup build (data_build_tool/selectors.yml): the seeds, every model and elementary's tables, without the data
#   tests of a load. silver and gold are created empty, or keep what they hold
# - not the ddl: postgres-init runs it on every up (docker/compose.yaml)
# - in the publish pool, as every dbt task, so it never meets a load's or refresh_gold's dbt task. still never run it
#   during a load: between audit and publish it would rebuild staging without the load
from datetime import datetime

from airflow.sdk import dag
from utils.dbt_task import DBT_STATE_FOLDER_SETUP_BUILD, check_connection, make_dbt_task


@dag(
    dag_id="setup_warehouse",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    # one setup at a time: its builds share one folder, DBT_STATE_FOLDER_SETUP_BUILD
    max_active_runs=1,
    # a new airflow database starts it unpaused: the setup script triggers it right after up
    is_paused_upon_creation=False,
    # a failed setup is looked at before it runs again
    default_args={"retries": 0},
    tags=["setup"],
)
def setup_warehouse():
    # the connection first, so a wrong profile or a database not up fails here, before any build
    connection_checked = check_connection(DBT_STATE_FOLDER_SETUP_BUILD)

    # one dbt process, so each schema is created once, before any node runs
    setup_built = make_dbt_task("setup_build", "build --selector setup", DBT_STATE_FOLDER_SETUP_BUILD)

    connection_checked >> setup_built


setup_warehouse()
