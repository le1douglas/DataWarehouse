# the load dag, load_dataset, started by hand with the dataset and the file to load
# - ingest writes the file to bronze, dbt audits the load, and only an accepted load is published to silver and gold
# - each step writes the load's state to dw_control.ctl_loads, which dbt reads to choose the load
# - every run ends its load, so a dataset has at most one open load
# - an outage between a dbt step and its state write can leave one open: the next run stops before ingest
# - audit and publish are one dbt build each: which model or test failed is in the task's log
import csv
import hashlib
import io
import os
from pathlib import Path
from uuid import uuid7

import pandas as pd
import psycopg
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import Param, dag, get_current_context, task
from psycopg import sql

# the name gives the bronze table (brnz_<dataset>) and the dbt models (stg_, slvr_<dataset>)
_DATASETS = ["journal_entries", "plants_batches"]

# one slot, shared with refresh_metadata, so it never builds or alters a gold table during a publish. created by
# airflow-init (docker/compose.yaml)
_PUBLISH_POOL = "publish"

# what the load's dbt builds write, its own role in the dbt-state volume (x-dbt-env in docker/compose.yaml)
# - one load at a time, so one folder
_DBT_FOLDERS = "--target-path $DBT_STATE_DIR/load/target --log-path $DBT_STATE_DIR/load/logs"


# a load in one of these states is in staging
_OPEN_STATES = ["landed", "accepted"]

# how every file is read, the same for the csv module and pandas
# - utf-8-sig: a BOM at the start is stripped
# - doublequote: a quote inside a quoted value is written twice, "a ""quoted"" word"
# - no escape character: a backslash is an ordinary character
# - a space after the delimiter belongs to the value
_ENCODING = "utf-8-sig"
_DIALECT = {"delimiter": ",", "quotechar": '"', "doublequote": True, "escapechar": None, "skipinitialspace": False}

# bronze's own columns, never in the file
_LOAD_COLUMNS = ["row_id", "load_id"]


# a file that cannot be a load: ctl_loads gets it as refused, bronze gets no rows
class _Refused(Exception):
    pass


def _connect() -> psycopg.Connection:
    # dbt's connection (data_build_tool/profiles.yml), set on the scheduler (docker/compose.yaml)
    # - as a context manager it commits, or rolls back on an error, then closes
    return psycopg.connect(
        host=os.environ["DBT_HOST"],
        port=os.environ["DBT_PORT"],
        dbname=os.environ["DBT_DBNAME"],
        user=os.environ["DBT_USER"],
        password=os.environ["DBT_ENV_SECRET_PASSWORD"],
    )


def _open_loads(source: str) -> list[tuple[str, str]]:
    with _connect() as connection, connection.cursor() as cursor:
        cursor.execute(
            "select load_id::text, state from dw_control.ctl_loads"
            " where source = %s and state = any(%s) order by load_id",
            (source, _OPEN_STATES),
        )
        return cursor.fetchall()


def _record(load_id: str, state: str) -> None:
    with _connect() as connection, connection.cursor() as cursor:
        cursor.execute(
            "update dw_control.ctl_loads set state = %s, updated_at = clock_timestamp() where load_id = %s",
            (state, load_id),
        )
        # a load that was never landed has no row: a bug, not a state
        if cursor.rowcount != 1:
            raise RuntimeError(f"load {load_id}: {cursor.rowcount} rows in ctl_loads, expected 1")


def _insert_load(
    connection: psycopg.Connection, load_id: str, source: str, state: str, uri: str, content_hash: str
) -> None:
    connection.execute(
        "insert into dw_control.ctl_loads (load_id, source, state, uri, content_hash) values (%s, %s, %s, %s, %s)",
        (load_id, source, state, uri, content_hash),
    )


def _user_file(file_path: str) -> Path:
    # file_path is relative to the user files folder, and must stay inside it
    # - a typo is not a load: the task fails and nothing is recorded
    root = Path(os.environ["USER_FILES_MOUNT"]).resolve()
    path = (root / file_path).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"{file_path} is outside the user files folder {root}")
    if not path.is_file():
        raise FileNotFoundError(f"{path} is missing or not a file")
    return path


def _refuse_seen(connection: psycopg.Connection, content_hash: str) -> None:
    # the same file twice is one load twice
    # - a failed load is a publish that broke, with a good file: it can be sent again
    rows = connection.execute(
        "select load_id::text, state from dw_control.ctl_loads where content_hash = %s and state <> 'failed'",
        (content_hash,),
    ).fetchall()
    if rows:
        listed = ", ".join(f"{load_id} ({state})" for load_id, state in rows)
        raise _Refused(f"the same file was loaded before: {listed}")


def _read_csv(content: bytes) -> tuple[list[str], pd.DataFrame]:
    # every value stays the text the file holds: an empty field is '', staging makes it null
    if b"\x00" in content:
        raise _Refused("the file holds a NUL byte, which postgres cannot store")
    try:
        text = content.decode(_ENCODING)
    except UnicodeDecodeError as error:
        raise _Refused(f"not utf-8: {error}") from error

    # every row has as many fields as the header, else refused naming its line
    # - pandas pads a short row with '', so the csv module counts them
    # - a blank line is skipped, as pandas does
    # - strict: a quoting error fails the read
    # - a field over the csv module's limit (131 072 characters) fails it too
    # - an error names the line its row starts on: a quoted value can span lines, and a stray quote runs to the end
    row_start = 1
    try:
        reader = csv.reader(io.StringIO(text, newline=""), strict=True, **_DIALECT)
        header = next(reader, None)
        if header is None:
            raise _Refused("the file is empty, not even a header")
        row_count = 0
        row_start = reader.line_num + 1
        for row in reader:
            if row and len(row) != len(header):
                raise _Refused(f"line {row_start} has {len(row)} fields, the header {len(header)}")
            row_count += bool(row)
            row_start = reader.line_num + 1
    except csv.Error as error:
        raise _Refused(f"line {row_start}: {error}") from error

    # header=None: the header is the first row, so a name given twice is not renamed
    rows = pd.read_csv(
        io.StringIO(text, newline=""),
        header=None,
        dtype=str,
        keep_default_na=False,
        na_filter=False,
        **_DIALECT,
    ).iloc[1:]
    # both readers must see the same rows, or the line numbers above are not the file's
    if len(rows) != row_count:
        raise _Refused(f"pandas reads {len(rows)} rows, the csv module {row_count}")
    return header, rows


def _check_header(connection: psycopg.Connection, dataset: str, header: list[str]) -> None:
    # the header holds bronze's columns, each once, in any order
    bronze = {
        name
        for (name,) in connection.execute(
            "select column_name from information_schema.columns where table_schema = 'dw_bronze' and table_name = %s",
            (f"brnz_{dataset}",),
        )
    } - set(_LOAD_COLUMNS)
    problems = []
    if missing := sorted(bronze - set(header)):
        problems.append(f"missing {missing}")
    if extra := sorted(set(header) - bronze):
        problems.append(f"not in bronze {extra}")
    if twice := sorted({name for name in header if header.count(name) > 1}):
        problems.append(f"twice {twice}")
    if problems:
        raise _Refused("the header does not match dw_bronze.brnz_" + dataset + ": " + "; ".join(problems))


def _ingest(dataset: str, load_id: str, file_path: str) -> None:
    path = _user_file(file_path)
    uri = path.as_uri()
    content = path.read_bytes()
    content_hash = hashlib.sha256(content).hexdigest()

    # a refusal is recorded in its own transaction, then fails the task: the reason is in its log
    # - any other error (the database down, a bug) records nothing
    with _connect() as connection:
        try:
            _refuse_seen(connection, content_hash)
            header, rows = _read_csv(content)
            _check_header(connection, dataset, header)
        except _Refused as refusal:
            connection.rollback()
            _insert_load(connection, load_id, dataset, "refused", uri, content_hash)
            connection.commit()
            raise _Refused(f"{dataset}: {uri} refused: {refusal}") from refusal

        # landed and the rows in one transaction: either both are there or neither
        # - copy names the columns in the header's order. row_id takes its default
        _insert_load(connection, load_id, dataset, "landed", uri, content_hash)
        copy_sql = sql.SQL("copy dw_bronze.{table} ({columns}) from stdin").format(
            table=sql.Identifier(f"brnz_{dataset}"),
            columns=sql.SQL(", ").join(map(sql.Identifier, ["load_id", *header])),
        )
        with connection.cursor() as cursor, cursor.copy(copy_sql) as copy:
            for row in rows.itertuples(index=False, name=None):
                copy.write_row((load_id, *row))
    print(f"{dataset}: {uri} landed as {load_id}, {len(rows)} rows")


def _record_on_failure(state: str):
    # ends the load in state. the task still fails, so airflow's failure alert is the notification
    def callback(context) -> None:
        _record(context["ti"].xcom_pull(task_ids="make_load_id"), state)

    return callback


@dag(
    dag_id="load_dataset",
    schedule=None,
    catchup=False,
    # one load at a time, of any dataset: a dataset has at most one open load, and the dbt builds share one folder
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
    def no_open_load() -> None:
        # a load left open by an outage would sit in staging next to the new one, and the audit would judge both
        # - a person ends it in ctl_loads (refused or failed), then the file is sent again
        dataset = get_current_context()["params"]["dataset"]
        open_loads = _open_loads(dataset)
        if open_loads:
            listed = ", ".join(f"{load_id} ({state})" for load_id, state in open_loads)
            raise RuntimeError(f"{dataset} has an open load, end it in dw_control.ctl_loads first: {listed}")

    @task
    def make_load_id() -> str:
        # time ordered, like postgres' uuidv7()
        return str(uuid7())

    @task
    def ingest(load_id: str) -> None:
        # the file to bronze and its landed row in ctl_loads, or refused with no rows
        params = get_current_context()["params"]
        _ingest(params["dataset"], load_id, params["file_path"])

    # the staging view and every data test of the load
    # - any failure, a data test or a dbt error, refuses the whole load: the file is fixed and sent again
    # - the failing rows are in elementary's test_result_rows
    # - params.dataset is one of _DATASETS: airflow checks the params when the run starts
    # - dbt reads the project from the folder it runs in (DBT_PROJECT_DIR: docker/pipeline/Dockerfile)
    audit = BashOperator(
        task_id="audit",
        bash_command=f"dbt build --select stg_{{{{ params.dataset }}}} {_DBT_FOLDERS}",
        cwd=os.environ["DBT_PROJECT_DIR"],
        on_failure_callback=_record_on_failure("refused"),
    )

    @task
    def accepted(load_id: str) -> None:
        _record(load_id, "accepted")

    # silver takes the accepted load, then gold is built on it
    # - a failure fails the load: silver may hold it already, so a person looks before the file is sent again
    publish = BashOperator(
        task_id="publish",
        bash_command=f"dbt build --select slvr_{{{{ params.dataset }}}}+ {_DBT_FOLDERS}",
        cwd=os.environ["DBT_PROJECT_DIR"],
        on_failure_callback=_record_on_failure("failed"),
        pool=_PUBLISH_POOL,
    )

    @task
    def published(load_id: str) -> None:
        _record(load_id, "published")

    load_id = make_load_id()
    no_open_load() >> load_id
    ingest(load_id) >> audit >> accepted(load_id) >> publish >> published(load_id)


load_dataset()
