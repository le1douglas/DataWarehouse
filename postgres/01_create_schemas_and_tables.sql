-- run by postgres-init (docker/compose.yaml) on every up, so it must stay safe to run again: if not exists throughout
-- by hand: psql -v ON_ERROR_STOP=1 -f postgres/01_create_schemas_and_tables.sql
-- from an editor's SQL tab, a failure leaves the transaction open: run ROLLBACK
--
-- creates only what dbt does not:
-- - dw_bronze and its tables, which the load dag ingests into (airflow/dags/utils/ingestion/ingest_file.py)
-- - dw_control
-- dbt creates the other schemas and the staging views in dw_bronze

BEGIN;

-- run by hand, it would otherwise create the schemas in whatever database it is connected to
DO $$
BEGIN
    IF current_database() <> 'data_warehouse' THEN
        RAISE EXCEPTION 'Wrong database: connected to %, expected data_warehouse', current_database();
    END IF;
END $$;

CREATE SCHEMA IF NOT EXISTS dw_bronze;

-- the load metadata columns (docs/GLOSSARY.md): every bronze table inherits them, the source never sends them
-- - the same list as LOAD_METADATA_COLUMNS (airflow/dags/utils/database.py) and the load_metadata_columns var
--   (data_build_tool/dbt_project.yml)
-- - row_id is set here, since the file does not send it
-- - load_id and load_record_number have no default: ingest writes the load dag's load_id and each row's place in
--   the file, from 0 (from 1 before release 1.2.0)
-- - a bronze table gets the columns first, with their defaults and not null, but not the primary key: it declares
--   its own
-- - no rows of its own: a select from it reads these columns of every bronze table
-- - never dropped: the drop would need cascade, which drops every bronze table with it
CREATE TABLE IF NOT EXISTS dw_bronze.brnz_load_metadata_columns (
    row_id UUID NOT NULL DEFAULT uuidv7(),
    load_id UUID NOT NULL,
    load_record_number INTEGER NOT NULL
);


-- the data as the source sent it:
-- - all text and nullable: every rule is a dbt data test, which reports the row instead of failing the insert
-- - the load metadata columns from brnz_load_metadata_columns
-- - a dataset a web app writes: reading_status its first column, so the first of the file's (CLAUDE.md, Data rules)
CREATE TABLE IF NOT EXISTS dw_bronze.brnz_journal_entries (
    reading_status TEXT,
    date_time TEXT,
    device TEXT,
    room TEXT,
    bench TEXT,
    spot TEXT,
    ml TEXT,
    ec TEXT,
    ph TEXT,
    temperature TEXT,
    remarks TEXT,
    CONSTRAINT pk_brnz_journal_entries PRIMARY KEY (row_id)
) INHERITS (dw_bronze.brnz_load_metadata_columns);


CREATE TABLE IF NOT EXISTS dw_bronze.brnz_plants_batches (
    room TEXT,
    strain TEXT,
    pp_number TEXT,
    date_veg_start TEXT,
    date_flower_start TEXT,
    date_flower_end TEXT,
    plants_number TEXT,
    CONSTRAINT pk_brnz_plants_batches PRIMARY KEY (row_id)
) INHERITS (dw_bronze.brnz_load_metadata_columns);


CREATE TABLE IF NOT EXISTS dw_bronze.brnz_grosens_readings (
    reading_status TEXT,
    date_time TEXT,
    room TEXT,
    room_side TEXT,
    ec_min TEXT,
    ec_max TEXT,
    wc_min TEXT,
    wc_max TEXT,
    CONSTRAINT pk_brnz_grosens_readings PRIMARY KEY (row_id)
) INHERITS (dw_bronze.brnz_load_metadata_columns);


CREATE SCHEMA IF NOT EXISTS dw_control;

-- one row per state a load reaches (landed, accepted or refused, published or failed), append only:
-- - refused_at_ingest instead of landed: a file ingest refused, its only row, no rows in bronze
-- - its current state is its latest row
-- - written only by airflow (load_dataset.py): a load's dbt build gets the load_id from airflow, never reads it
-- - read by the ctl_failures views (data_build_tool/models/control), to name the load of each failure
-- - primary key (load_id, state): a load reaches each state once. airflow writes a state only after the one before it
--   (airflow/dags/utils/control/ctl_loads.py), the key also stops a task run twice at once
-- - dataset, uri, content_hash: the same on every row of a load
-- - dataset: the dataset the load belongs to, as in brnz_<dataset>
-- - uri: where the load came from, such as file:///user_files/journal_entries/...
-- - content_hash: the sha256 of what arrived, such as a file's bytes. null for a bad path: no file to hash
-- - state_description: the state in words, for people, such as 40 rows stored in bronze, or why ingest refused the
--   file (a bad path, a duplicate, not parsable, a header that does not match bronze). null when nothing was found
--   to describe it. an audit's failures in detail are in the ctl_failures views
CREATE TABLE IF NOT EXISTS dw_control.ctl_loads (
    load_id UUID NOT NULL,
    dataset TEXT NOT NULL,
    state TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    uri TEXT,
    content_hash TEXT,
    state_description TEXT,
    CONSTRAINT pk_ctl_loads PRIMARY KEY (load_id, state)
);



COMMIT;
