# started by hand:
# - before an OpenMetadata ingestion or a new Excel or Power BI model, which read gold's keys
# - to bring gold up to today without a load (fct_journal_entries__daily runs to the day of its build)
# it rebuilds gold, whose build adds back the keys it drops: never run it during a load
from datetime import datetime

from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.sdk import dag
from utils.dbt_task import DBT_STATE_FOLDER_METADATA_EXPORT, make_dbt_task, restore_keys


@dag(
    dag_id="refresh_gold",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    # one refresh at a time: its builds share one folder, DBT_STATE_FOLDER_METADATA_EXPORT
    max_active_runs=1,
    # a new airflow database starts it unpaused: a run started by hand would otherwise wait queued
    is_paused_upon_creation=False,
    # a failed refresh is looked at before it runs again
    default_args={"retries": 0},
    tags=["metadata"],
)
def refresh_gold():
    # gold rebuilt as a publish builds it, in one dbt build: which model or test failed is in the task's log
    # - silver is not touched, so no load is published
    # - dbt_constraints drops the keys of each gold table, and adds back each one whose test passed in this build
    # - a failed model leaves its keys missing: restore_keys adds them back
    gold = make_dbt_task("gold", "build --select path:models/gold", DBT_STATE_FOLDER_METADATA_EXPORT)

    # gold's keys back after a failed gold build, as load_dataset's restore_keys after a failed publish
    # - the same folder: its run_results.json replaces the failed build's, whose failure stays in the gold task's log
    keys_restored = restore_keys(DBT_STATE_FOLDER_METADATA_EXPORT)

    # the run's outcome: airflow judges a run by its last tasks
    # - without it, restore_keys succeeding after a failed gold build would make the run succeed
    # - upstream_failed when gold failed, so the run fails
    gold_built = EmptyOperator(task_id="gold_built")

    gold >> [keys_restored, gold_built]


refresh_gold()
