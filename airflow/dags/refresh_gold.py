# started by hand:
# - before an OpenMetadata ingestion or a new Excel or Power BI model, which read gold's keys
# - to bring gold up to today without a load (fct_journal_entries__daily runs to the day of its build)
# it rebuilds gold, whose build adds back the keys it drops: never run it during a load
import os
from datetime import datetime

from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.sdk import TriggerRule, dag

# the dbt_constraints tests, the only ones with these names: gold's keys (as in load_dataset.py)
_KEY_TESTS = "test_name:primary_key test_name:unique_key test_name:foreign_key"

# the loads' publish pool (load_dataset.py), so this dag never builds or alters a gold table during a publish
_PUBLISH_POOL = "publish"

# what the gold build writes: metadata-export, which OpenMetadata and the diagram read (x-dbt-env in
# docker/compose.yaml)
# - max_active_runs=1, so one folder
_DBT_FOLDERS = "--target-path $DBT_METADATA_EXPORT_DIR/target --log-path $DBT_METADATA_EXPORT_DIR/logs"


@dag(
    dag_id="refresh_gold",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    # a failed refresh is looked at before it runs again
    default_args={"retries": 0},
    tags=["metadata"],
)
def refresh_gold():
    # gold rebuilt as a publish builds it, in one dbt build: which model or test failed is in the task's log
    # - silver is not touched, so no load is published
    # - dbt_constraints drops the keys of each gold table, and adds back each one whose test passed in this build
    # - a failed model leaves its keys missing: restore_keys adds them back
    # - dbt reads the project from the folder it runs in (DBT_PROJECT_DIR: docker/pipeline/Dockerfile), so a new or
    #   changed gold model reaches the next run at once
    gold = BashOperator(
        task_id="gold",
        bash_command=f"dbt build --select path:models/gold {_DBT_FOLDERS}",
        cwd=os.environ["DBT_PROJECT_DIR"],
        pool=_PUBLISH_POOL,
    )

    # gold's keys back after a failed gold build, as load_dataset's restore_keys after a failed publish
    # - dbt test builds nothing, so it drops no key. a key whose test fails stays missing and fails the task
    # - the same folder: its run_results.json replaces the failed build's, whose failure stays in the gold task's log
    restore_keys = BashOperator(
        task_id="restore_keys",
        bash_command=f"dbt test --select {_KEY_TESTS} {_DBT_FOLDERS}",
        cwd=os.environ["DBT_PROJECT_DIR"],
        pool=_PUBLISH_POOL,
        trigger_rule=TriggerRule.ONE_FAILED,
    )

    # the run's outcome: airflow judges a run by its last tasks
    # - without it, restore_keys succeeding after a failed gold build would make the run succeed
    # - upstream_failed when gold failed, so the run fails
    gold_built = EmptyOperator(task_id="gold_built")

    gold >> [restore_keys, gold_built]


refresh_gold()
