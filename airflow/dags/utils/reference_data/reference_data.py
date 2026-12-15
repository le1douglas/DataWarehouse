# the reference data a webapp reads as it starts: the rows of a ref_ model of dw_silver (data_build_tool/models/ref)
# - imported as utils.reference_data.reference_data: the dags folder is on the python path
# - every value as text, None for null: the xcom is json, and the webapp reads text as a csv does
import os
from pathlib import Path

from psycopg import sql
from psycopg.rows import dict_row

from utils.database import connect, read_query

# the reference models of the dbt project (DBT_PROJECT_DIR: docker/Dockerfile)
_REF_FOLDER = Path(os.environ["DBT_PROJECT_DIR"]) / "models" / "ref"
_REFERENCE_ROWS = read_query(__file__, "reference_rows")


def list_references() -> list[str]:
    # every ref_ model, by its file: the dropdown of the dag's param, read each time the dag is parsed, no database
    return sorted(path.stem for path in _REF_FOLDER.glob("ref_*.sql"))


def read_reference_rows(reference: str) -> list[dict[str, str | None]]:
    # every row of dw_silver.<reference>, each a column → its value as text
    query = sql.SQL(_REFERENCE_ROWS).format(reference=sql.Identifier(reference))
    with connect() as connection, connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(query).fetchall()
    return [{column: None if value is None else str(value) for column, value in row.items()} for row in rows]
