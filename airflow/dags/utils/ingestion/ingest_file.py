# a file to bronze: brnz_<dataset> gets its rows and ctl_loads its landed row, or ctl_loads gets it
# refused_at_ingest
# - imported as utils.ingestion.ingest_file: the dags folder is on the python path
# - any source, any format: the caller hands over the uri, how to fetch the content and how to parse it
# - a refusal (utils.ingestion.refused_at_ingest) is a file that cannot be a load: fetch or parse refuses it, it was
#   loaded before, or its header does not match bronze
import hashlib
from collections.abc import Callable

import psycopg
from psycopg import sql

from utils.control import ctl_loads
from utils.database import LOAD_METADATA_COLUMNS, connect, read_query
from utils.ingestion.refused_at_ingest import RefusedAtIngest

# the queries, in sql/ next to this file
_BRONZE_COLUMNS = read_query(__file__, "bronze_columns")


def _refuse_seen(connection: psycopg.Connection, content_hash: str) -> None:
    # the same file twice is one load twice
    # - a failed load is a publish that broke, with a good file: it can be sent again
    if loads := ctl_loads.loads_not_failed(connection, content_hash):
        listed = ", ".join(f"{load_id} ({state})" for load_id, state in loads)
        raise RefusedAtIngest(f"the same file was loaded before: {listed}")


def _check_header(connection: psycopg.Connection, dataset: str, header: list[str]) -> None:
    # the header holds bronze's columns, each once, in any order, without the load metadata columns
    columns = connection.execute(_BRONZE_COLUMNS, {"table_name": f"brnz_{dataset}"}).fetchall()
    bronze = {name for (name,) in columns} - set(LOAD_METADATA_COLUMNS)
    problems = []
    if missing := sorted(bronze - set(header)):
        problems.append(f"missing {missing}")
    if extra := sorted(set(header) - bronze):
        problems.append(f"not in bronze {extra}")
    if twice := sorted({name for name in header if header.count(name) > 1}):
        problems.append(f"twice {twice}")
    if problems:
        raise RefusedAtIngest("the header does not match dw_bronze.brnz_" + dataset + ": " + "; ".join(problems))


def ingest(
    dataset: str,
    load_id: str,
    uri: str,
    fetch: Callable[[], bytes],
    parse: Callable[[bytes], tuple[list[str], list[tuple[str, ...]]]],
) -> None:
    # uri: where the file is, written to ctl_loads, even when fetch finds nothing there
    # fetch: the file's content, or RefusedAtIngest (a bad path). called here, so its refusal is recorded too
    # parse: the content as its header and its rows, every value text, or RefusedAtIngest (cannot be parsed)
    content_hash = None

    # a refusal is recorded in its own transaction, then fails the task
    # - the reason is in ctl_loads (dw_control.ctl_failures__ingest) and in the task's log
    # - content_hash: none when fetch refused, there is no content to hash
    # - any other error (the database down, a bug) records nothing
    with connect() as connection:
        try:
            content = fetch()
            content_hash = hashlib.sha256(content).hexdigest()
            _refuse_seen(connection, content_hash)
            header, rows = parse(content)
            _check_header(connection, dataset, header)
        except RefusedAtIngest as refusal:
            connection.rollback()
            ctl_loads.insert_load(connection, load_id, dataset, "refused_at_ingest", uri, content_hash, str(refusal))
            connection.commit()
            raise RefusedAtIngest(f"{dataset}: {uri} refused: {refusal}") from refusal

        # landed and the rows in one transaction: either both are there or neither
        # - copy names the columns in the header's order. row_id takes its default
        # - load_record_number: 1 for the first row after the header
        ctl_loads.insert_load(
            connection, load_id, dataset, "landed", uri, content_hash, f"{len(rows)} rows stored in bronze"
        )
        copy_sql = sql.SQL("copy dw_bronze.{table} ({columns}) from stdin").format(
            table=sql.Identifier(f"brnz_{dataset}"),
            columns=sql.SQL(", ").join(map(sql.Identifier, ["load_id", "load_record_number", *header])),
        )
        with connection.cursor() as cursor, cursor.copy(copy_sql) as copy:
            for load_record_number, row in enumerate(rows, start=1):
                copy.write_row((load_id, load_record_number, *row))
    print(f"{dataset}: {uri} landed as {load_id}, {len(rows)} rows")
