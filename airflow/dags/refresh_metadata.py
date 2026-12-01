# started by hand:
# - before an OpenMetadata ingestion or a new Excel or Power BI model, which read gold's keys
# - to bring gold up to today without a load (fct_journal_entries__daily runs to the day of its build)
# it rebuilds gold and adds back the keys a rebuild drops: never run it during a load
import os
from datetime import datetime

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag

# the dbt_constraints tests, the only ones with these names
# - the package's on-run-end hook adds the key of each test that passed and is missing
# - a key whose test fails, or whose table does not exist yet, stays missing and fails the task, after the others
_KEY_TESTS = "test_name:primary_key test_name:unique_key test_name:foreign_key"

# the loads' publish pool (load_dataset.py), so this dag never builds or alters a gold table during a publish
_PUBLISH_POOL = "publish"

# what the gold build writes, its own role in the dbt-state volume (x-dbt-env in docker/compose.yaml)
# - max_active_runs=1, so one folder
_DBT_FOLDERS = "--target-path $DBT_STATE_DIR/refresh-metadata/target --log-path $DBT_STATE_DIR/refresh-metadata/logs"


@dag(
    dag_id="refresh_metadata",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    # a failed refresh is looked at before it runs again
    default_args={"retries": 0},
    tags=["metadata"],
)
def refresh_metadata():
    # gold rebuilt as a publish builds it, in one dbt build: which model or test failed is in the task's log
    # - silver is not touched, so no load is published
    # - dbt reads the project from the folder it runs in (DBT_PROJECT_DIR: docker/pipeline/Dockerfile), so a new or
    #   changed gold model reaches the next run at once
    gold = BashOperator(
        task_id="gold",
        bash_command=f"dbt build --select path:models/gold {_DBT_FOLDERS}",
        cwd=os.environ["DBT_PROJECT_DIR"],
        pool=_PUBLISH_POOL,
    )

    keys = BashOperator(
        task_id="keys",
        # - the package is on only in this dbt run; dbt test builds nothing, so it drops no key
        # - its own target, metadata-export, which OpenMetadata and the diagram read
        # - --vars forces a full parse, kept in this folder
        bash_command=(
            f"dbt test --select {_KEY_TESTS} --vars '{{dbt_constraints_enabled: true}}'"
            " --target-path $DBT_METADATA_EXPORT_DIR/target --log-path $DBT_METADATA_EXPORT_DIR/logs"
        ),
        cwd=os.environ["DBT_PROJECT_DIR"],
        pool=_PUBLISH_POOL,
    )

    # a failed gold build adds no keys
    gold >> keys


refresh_metadata()
