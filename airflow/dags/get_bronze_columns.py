# the columns of a bronze table, in its order, for a webapp to write its file in: started by a webapp when it starts,
# through the REST API
# - the columns a file sends: without the load metadata columns
# - the xcom return_value of the task get_columns, such as ["date_time", "reading_status", ...]
# - it only reads: any number of runs at once, and during a load
# - the retries are here, not in the webapp: it starts one run and waits for its end
from datetime import datetime, timedelta

from airflow.sdk import Param, dag, get_current_context, task
from airflow.sdk.exceptions import AirflowFailException
from utils.database import connect, get_bronze_column_names
from utils.datasets import list_datasets


@dag(
    dag_id="get_bronze_columns",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    # a paused dag queues the webapp's run forever: its start would wait until it gives up
    is_paused_upon_creation=False,
    # a database blip delays the webapp's start, it does not stop it. within its wait, START_TIMEOUT
    # (python/src/webapps/core/warehouse/bronze_columns.py)
    default_args={"retries": 3, "retry_delay": timedelta(seconds=10)},
    tags=["webapps"],
    params={
        # the bronze table is brnz_<dataset>
        "dataset": Param(type="string", enum=list_datasets(), description="the dataset whose columns to get"),
    },
)
def get_bronze_columns():
    @task
    def get_columns() -> list[str]:
        # no columns: a staging model without its bronze table, so the run fails instead of handing the webapp an
        # empty file
        # - at once: a retry would find none again
        dataset = get_current_context()["params"]["dataset"]
        with connect() as connection:
            columns = get_bronze_column_names(connection, dataset)
        if not columns:
            raise AirflowFailException(f"no table dw_bronze.brnz_{dataset}")
        print(f"brnz_{dataset}: {', '.join(columns)}")
        return columns

    get_columns()


get_bronze_columns()
