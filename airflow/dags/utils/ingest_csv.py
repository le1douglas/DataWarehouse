# a csv file to bronze: brnz_<dataset> gets its rows and ctl_loads its landed row, or ctl_loads gets it refused
# - imported as utils.ingest_csv: the dags folder is on the python path
# - a refusal is a file that cannot be a load: duplicate, not parsable, a header that does not match bronze
import hashlib
import io
import os
from pathlib import Path

import pandas as pd
import psycopg
from psycopg import sql

from utils import ctl_loads
from utils.constants import LOAD_METADATA_COLUMNS

# how pandas reads every file
# - utf-8-sig: a BOM at the start is stripped
# - doublequote: a quote inside a quoted value is written twice, "a ""quoted"" word"
# - no escape character: a backslash is an ordinary character
# - a space after the delimiter belongs to the value
_ENCODING = "utf-8-sig"
_DIALECT = {"delimiter": ",", "quotechar": '"', "doublequote": True, "escapechar": None, "skipinitialspace": False}

# the loads of a file that did not fail, with their current state: each load's latest row
_LOADS_NOT_FAILED = """
with
current_states as (
    select distinct on (ctl_loads.load_id)
        ctl_loads.load_id,
        ctl_loads.state
    from dw_control.ctl_loads
    where ctl_loads.content_hash = %(content_hash)s
    order by ctl_loads.load_id, ctl_loads.recorded_at desc
)

select
    current_states.load_id::text,
    current_states.state
from current_states
where current_states.state != 'failed'
"""


# a file that cannot be a load: ctl_loads gets it as refused, bronze gets no rows
class _Refused(Exception):
    pass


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
    rows = connection.execute(_LOADS_NOT_FAILED, {"content_hash": content_hash}).fetchall()
    if rows:
        listed = ", ".join(f"{load_id} ({state})" for load_id, state in rows)
        raise _Refused(f"the same file was loaded before: {listed}")


def _read_csv(content: bytes) -> tuple[list[str], pd.DataFrame]:
    # a file pandas cannot parse is refused, nothing else is checked here
    # - every value stays the text the file holds: an empty field is '', staging makes it null
    # - header=None: the header is the first row, so a name given twice is not renamed
    try:
        table = pd.read_csv(
            io.BytesIO(content),
            encoding=_ENCODING,
            header=None,
            dtype=str,
            keep_default_na=False,
            na_filter=False,
            **_DIALECT,
        )
    except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as error:
        raise _Refused(f"cannot be parsed: {error}") from error
    return table.iloc[0].tolist(), table.iloc[1:]


def _check_header(connection: psycopg.Connection, dataset: str, header: list[str]) -> None:
    # the header holds bronze's columns, each once, in any order, without the load metadata columns
    bronze = {
        name
        for (name,) in connection.execute(
            "select column_name from information_schema.columns where table_schema = 'dw_bronze' and table_name = %s",
            (f"brnz_{dataset}",),
        )
    } - set(LOAD_METADATA_COLUMNS)
    problems = []
    if missing := sorted(bronze - set(header)):
        problems.append(f"missing {missing}")
    if extra := sorted(set(header) - bronze):
        problems.append(f"not in bronze {extra}")
    if twice := sorted({name for name in header if header.count(name) > 1}):
        problems.append(f"twice {twice}")
    if problems:
        raise _Refused("the header does not match dw_bronze.brnz_" + dataset + ": " + "; ".join(problems))


def ingest(dataset: str, load_id: str, file_path: str) -> None:
    path = _user_file(file_path)
    uri = path.as_uri()
    content = path.read_bytes()
    content_hash = hashlib.sha256(content).hexdigest()

    # a refusal is recorded in its own transaction, then fails the task
    # - the reason is in ctl_loads (dw_control.ctl_failures__ingest) and in the task's log
    # - any other error (the database down, a bug) records nothing
    with ctl_loads.connect() as connection:
        try:
            _refuse_seen(connection, content_hash)
            header, rows = _read_csv(content)
            _check_header(connection, dataset, header)
        except _Refused as refusal:
            connection.rollback()
            ctl_loads.insert_load(connection, load_id, dataset, "refused", uri, content_hash, str(refusal))
            connection.commit()
            raise _Refused(f"{dataset}: {uri} refused: {refusal}") from refusal

        # landed and the rows in one transaction: either both are there or neither
        # - copy names the columns in the header's order. row_id takes its default
        # - load_record_number: 1 for the first row after the header. a value with a line break is still one row
        ctl_loads.insert_load(connection, load_id, dataset, "landed", uri, content_hash)
        copy_sql = sql.SQL("copy dw_bronze.{table} ({columns}) from stdin").format(
            table=sql.Identifier(f"brnz_{dataset}"),
            columns=sql.SQL(", ").join(map(sql.Identifier, ["load_id", "load_record_number", *header])),
        )
        with connection.cursor() as cursor, cursor.copy(copy_sql) as copy:
            for load_record_number, row in enumerate(rows.itertuples(index=False, name=None), start=1):
                copy.write_row((load_id, load_record_number, *row))
    print(f"{dataset}: {uri} landed as {load_id}, {len(rows)} rows")
