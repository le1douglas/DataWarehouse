# the warehouse as the dags see it: their connection, their queries, and the columns every bronze table shares
# - imported as utils.database: the dags folder is on the python path
import os
from pathlib import Path

import psycopg

# the load metadata columns (docs/GLOSSARY.md): every bronze table inherits them, the source never sends them
# - the same list as dw_bronze.brnz_load_metadata_columns (postgres/01_create_schemas_and_tables.sql) and the
#   load_metadata_columns var (data_build_tool/dbt_project.yml)
LOAD_METADATA_COLUMNS = ("row_id", "load_id", "load_record_number")


def connect() -> psycopg.Connection:
    # dbt's connection (data_build_tool/profiles.yml), set on the scheduler (docker/compose.yaml)
    # - as a context manager it commits, or rolls back on an error, then closes
    return psycopg.connect(
        host=os.environ["DBT_HOST"],
        port=os.environ["DBT_PORT"],
        dbname=os.environ["DBT_DBNAME"],
        user=os.environ["DBT_USER"],
        password=os.environ["DBT_ENV_SECRET_PASSWORD"],
    )


def read_query(module_file: str, name: str) -> str:
    # a query from sql/<name>.sql next to the module, read once, when the module is imported
    # - module_file: the module's __file__
    # - psycopg reads every % in the text, comments too, as a parameter: write %% for a literal one
    return (Path(module_file).parent / "sql" / f"{name}.sql").read_text(encoding="utf-8")
