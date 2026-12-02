# the load dag, load_dataset, started by hand with the dataset and the file to load
# - ingest writes the file to bronze, dbt audits the load, and only an accepted load is published to silver and gold
# - each step writes the load's state to dw_control.ctl_loads. no dbt build of a load reads it: it gets the load_id
#   as a var. only the ctl_failures views read it
# - every run ends its load
# - each state write is a task run on the step's outcome: a load stays open only if that task fails, retries included
# - a load left open blocks no other load, only the same file sent again (ingest_csv._refuse_seen)
# - audit and publish are one dbt build each: which model or test failed is in the task's log
import os
from datetime import timedelta
from uuid import uuid7

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import Param, TriggerRule, dag, get_current_context, task
from utils import ctl_loads, ingest_csv

# the name gives the bronze table (brnz_<dataset>) and the dbt models (stg_, slvr_<dataset>)
_DATASETS = ["journal_entries", "plants_batches"]

# one slot, shared with refresh_gold, so it never builds or alters a gold table during a publish. created by
# airflow-init (docker/compose.yaml)
_PUBLISH_POOL = "publish"

# what the load's dbt builds write, its own role in the dbt-state volume (x-dbt-env in docker/compose.yaml)
# - one load at a time, so one folder
_DBT_FOLDERS = "--target-path $DBT_STATE_DIR/load/target --log-path $DBT_STATE_DIR/load/logs"

# the run's load_id, to dbt as a var: staging selects only that load (macros/is_selected_load.sql)
# - a var changes dbt's parse, so the load's folder parses the whole project again once per load: a few seconds
# - rendered by airflow into the command, so the task's rendered template shows the uuid
# - quoted, so yaml reads the uuid as text. not an f-string: the braces stay as written
_DBT_LOAD_VAR = "--vars \"{load_id: '{{ ti.xcom_pull(task_ids='make_load_id') }}'}\""

# the dbt_constraints tests, the only ones with these names: gold's keys
_KEY_TESTS = "test_name:primary_key test_name:unique_key test_name:foreign_key"


# a state write is a task of its own, retried: a database blip delays it, it does not leave the load open
_RECORD_RETRIES = {"retries": 3, "retry_delay": timedelta(seconds=30)}


@dag(
    dag_id="load_dataset",
    schedule=None,
    catchup=False,
    # one load at a time, of any dataset: the dbt builds share one folder, and the staging view holds the load from
    # audit to publish
    max_active_runs=1,
    # no retries: a failed run ends its load, the file is sent again as a new load
    default_args={"retries": 0},
    tags=["load"],
    params={
        # the name gives the bronze table (brnz_<dataset>) and the dbt models (stg_, slvr_<dataset>)
        "dataset": Param(type="string", enum=_DATASETS, description="the dataset the file belongs to"),
        # relative to the user files folder (USER_FILES_DIR in the env file)
        "file_path": Param(
            type="string",
            minLength=1,
            description="relative to the user files folder, such as webapps/journal_entries/2026-12-01-morning.csv",
        ),
    },
)
def load_dataset():
    @task
    def make_load_id() -> str:
        # time ordered, like postgres' uuidv7()
        return str(uuid7())

    @task
    def ingest(load_id: str) -> None:
        # the file to bronze and its landed row in ctl_loads, or refused with no rows
        params = get_current_context()["params"]
        ingest_csv.ingest(params["dataset"], load_id, params["file_path"])

    # the staging view of the load and every data test of it
    # - any failure, a data test or a dbt error, refuses the whole load: the file is fixed and sent again
    # - what failed is in dw_control.ctl_failures__rows and ctl_failures__tests
    # - params.dataset is one of _DATASETS: airflow checks the params when the run starts
    # - dbt reads the project from the folder it runs in (DBT_PROJECT_DIR: docker/pipeline/Dockerfile)
    # - the view keeps the load_id until the next audit: publish reads it from there
    audit = BashOperator(
        task_id="audit",
        bash_command=f"dbt build --select stg_{{{{ params.dataset }}}} {_DBT_LOAD_VAR} {_DBT_FOLDERS}",
        cwd=os.environ["DBT_PROJECT_DIR"],
    )

    # each state write is a task run on the step's outcome, not a callback
    # - a task is kept in airflow's database: after a crash or a restart it still runs, a callback may never run
    # - a step whose process died is failed by airflow, so its load is still ended
    @task(**_RECORD_RETRIES)
    def accepted(load_id: str) -> None:
        ctl_loads.record_required(load_id, "accepted")

    # one_failed: audit failed, or a step before it did (upstream_failed)
    # - ingest refused the file or failed before landing it: no landed load, nothing to end
    # - ingest landed it but its task did not end well: the load is refused, the file sent again
    @task(trigger_rule=TriggerRule.ONE_FAILED, **_RECORD_RETRIES)
    def refused(load_id: str) -> None:
        ctl_loads.record(load_id, "refused")

    # silver takes the accepted load from the staging view, then gold is built on it
    # - the same var as audit, so this build parses nothing again
    # - a failure fails the load: silver may hold it already, so a person looks before the file is sent again
    publish = BashOperator(
        task_id="publish",
        bash_command=f"dbt build --select slvr_{{{{ params.dataset }}}}+ {_DBT_LOAD_VAR} {_DBT_FOLDERS}",
        cwd=os.environ["DBT_PROJECT_DIR"],
        pool=_PUBLISH_POOL,
    )

    @task(**_RECORD_RETRIES)
    def published(load_id: str) -> None:
        ctl_loads.record_required(load_id, "published")

    # one_failed: publish failed, or a step before it did
    # - a load that was never accepted is not moved (ctl_loads.record): refused ends it
    @task(trigger_rule=TriggerRule.ONE_FAILED, **_RECORD_RETRIES)
    def failed(load_id: str) -> None:
        ctl_loads.record(load_id, "failed")

    # gold's keys back after a failed publish: its dbt_constraints dropped the keys of each gold table it rebuilds,
    # and adds back only those whose test ran and passed in it
    # - on publish's outcome, not after failed: a failed state write does not skip it
    # - one_failed also runs it after a refused load: gold is untouched, it adds nothing
    # - dbt test builds nothing, so it drops no key. a key whose test fails stays missing and fails the task
    # - the load's var and folder: the project parsed by audit is reused
    restore_keys = BashOperator(
        task_id="restore_keys",
        bash_command=f"dbt test --select {_KEY_TESTS} {_DBT_LOAD_VAR} {_DBT_FOLDERS}",
        cwd=os.environ["DBT_PROJECT_DIR"],
        pool=_PUBLISH_POOL,
        trigger_rule=TriggerRule.ONE_FAILED,
    )

    # make_load_id first: ingest and every state write need the load_id
    # - refused also follows accepted: a load whose accepted could not be written is refused, not left open
    # - published stays a last task: when any step fails it is upstream_failed, so the run fails
    load_id = make_load_id()
    accepted_load = accepted(load_id)
    ingest(load_id) >> audit >> accepted_load >> publish >> published(load_id)
    [audit, accepted_load] >> refused(load_id)
    publish >> [failed(load_id), restore_keys]


load_dataset()
