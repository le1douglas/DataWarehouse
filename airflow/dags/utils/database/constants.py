# values more than one module of the dags needs
# - imported as utils.database.constants: the dags folder is on the python path

# the load metadata columns (docs/GLOSSARY.md): every bronze table inherits them, the source never sends them
# - the same list as dw_bronze.brnz_load_metadata_columns (postgres/01_create_schemas_and_tables.sql) and the
#   load_metadata_columns var (data_build_tool/dbt_project.yml)
LOAD_METADATA_COLUMNS = ("row_id", "load_id", "load_record_number")
