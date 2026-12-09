# Adding a dataset

How a new dataset gets into the warehouse: from the first sample file to its first load in prod. A new source is added one dataset at a time: each kind of file it sends is a dataset (`docs/GLOSSARY.md`).

Written from the two datasets there are, traced through the repo on 2026-12-08:
- `plants_batches`: a csv a person keeps, one row per plants batch, published as a dimension.
- `journal_entries`: a csv the drip and drain web app writes, one row per reading, published as a fact.

Not yet followed for a new dataset. Each time it is followed, it is corrected where it turned out wrong (see [Corrections](#corrections)).

## Who does what

- **You**: what only you know or decide (what the data means, its rules, what gold shows and to whom), what runs on Windows (the setup scripts, Excel, Power BI), anything on prod, and every commit, merge and release.
- **Claude**: in the dev container, on a `feature-*` branch: the code and the docs, the DDL on dev's database, the DAG runs on dev through Airflow's API, and reading their results. One step at a time, a report after each, and your OK before any change that is not a doc.

| # | Step | Who | What Claude needs from you |
|---|---|---|---|
| 1 | [Intake](#1-intake) | You answer, Claude asks | sample files, the answers to the intake list |
| 2 | [Name and glossary](#2-name-and-glossary) | Claude drafts | your OK on the names |
| 3 | [Feature branch](#3-feature-branch) | Claude, when you ask | |
| 4 | [Bronze table](#4-bronze-table) | Claude | your OK on the column list |
| 5 | [User files folder](#5-user-files-folder) | Claude | the folder name |
| 6 | [Reference data](#6-reference-data) | Claude | the content of any new seed |
| 7 | [Staging](#7-staging) | Claude | the wording of each message (the rules from intake) |
| 8 | [Silver](#8-silver) | Claude | the business key (from intake) |
| 9 | [Gold](#9-gold) | Claude | dimension or fact, precision, what the readers need |
| 10 | [Build on dev](#10-build-on-dev) | Claude | that no load runs |
| 11 | [Test loads on dev](#11-test-loads-on-dev) | Claude runs, you judge | whether each message tells the sender what to fix |
| 12 | [Readers](#12-readers) | You | |
| 13 | [Docs](#13-docs) | Claude | your OK on any CLAUDE.md change |
| 14 | [Commit, merge, release](#14-commit-merge-release) | You (Claude runs the git skills when you ask) | |
| 15 | [First load on prod](#15-first-load-on-prod) | You | |

A dataset a web app writes, as `journal_entries`, also needs the web app's side: see [Written by a web app](#written-by-a-web-app).

## 1. Intake

Everything after this step follows from the answers. Claude asks what the sample file leaves open, and writes the answers down in the dataset's own doc, `docs/<DATASET>.md` (such as `docs/GROSENS_READINGS.md`): its decisions, with the date and the options rejected, and its next steps. Tracked by git, unlike `.scratch/`, and kept up to date as the dataset is built.

### The file

- **Samples**: one good file and, if there are any, real bad ones: they show what goes wrong in practice. Put them in the dev user files folder (step 5), where git ignores them.
- **Who writes it**. This decides how strict staging is:
  - a program of ours (`journal_entries`, the web app): anything off is an upstream fault, refused. Only what our own format needs is mapped (`spot` to relative position).
  - a person (`plants_batches`): only what is unambiguous is mapped (`PP000366` to `PP-000366`, `dd/mm/yyyy` to ISO), anything else refused and fixed in the file.
  - a program that is not ours and cannot be fixed at its end: fixed in staging with code instead of refused. Not built yet (see [Not covered yet](#not-covered-yet)).
- **Format**: a csv with a header row, `,` as delimiter, UTF-8, `"` as quote (`airflow/dags/utils/ingestion/csv_file.py`). Anything else is not covered yet.
- **How it arrives**: a person drops it in the user files folder and starts `load_dataset` by hand (`plants_batches`), or a program writes it and starts the load through Airflow's API (`journal_entries`).
- **How often and how big**: files per day or month, rows per file.

### The content

- **Grain**: what one row is (a plants batch; a reading at one position at one time).
- **Each column**: what it means, its type (`text`, `integer`, `numeric`, `date`, `timestamptz`, `boolean`), its unit, its allowed values or range, whether it may be empty.
- **Dates and times**: the format as sent. A time without a zone is assumed `Europe/Amsterdam`, with a warning every time that is not true (CLAUDE.md, Data rules). Which day counts: for a datetime, the day as the source wrote it, `local_date`.
- **Empty and `n.a`**: what each means, and where each is allowed. Both become null.
- **Decimal separator**: `.` is the only one staging reads.
- **Business key**: the columns that identify one real-world thing, and what happens when it arrives again (the newest replaces the older one, with a warning). It can be columns staging derives (`journal_entries`: `local_date`, `absolute_position`), not only columns the file sends.
- **Rules across columns**: dates in order (`date_flower_end` after `date_flower_start`), a column required only when another says so (`reading_status`).
- **Rules on the file**: how many rows (`journal_entries` exactly 40, `plants_batches` at least one), other columns unique together (one plants batch per room and flowering dates).
- **Links**: to reference data (rooms, devices, positions) or to another dataset.
- **Mapping or refusing**: which odd values staging maps, and which it refuses.

### The output

- **Readers**: who reads it and how (Excel, Power BI, an app, OpenMetadata).
- **Gold**: a dimension (it describes a thing: `dim_plants_batches`) or a fact (it records what happened: `fct_journal_entries`), and any derived table (`fct_journal_entries__daily`, the growers' daily sheet).
- **Precision in gold**: times truncated, decimals rounded (`journal_entries`: to the second, `numeric(4,2)`).
- **Existing gold tables it changes**: as `plants_batches` gives `fct_journal_entries` its `pp_number`.
- **Messages**: who fixes a refused file, and the words they know: each data test's `description` is what they read.

## 2. Name and glossary

- The dataset's name: plural, snake case, the same everywhere (`docs/CODING_STANDARDS.md`, Naming). It gives `brnz_`, `stg_`, `slvr_` and the gold models their names, and it is the `dataset` param of the DAGs.
- `docs/GLOSSARY.md`: the dataset's terms, with what to avoid, in a section of its own (`### Plants batches`).

## 3. Feature branch

`feature-<name>` from `dev` (`docs/GIT_STANDARDS.md`, the skill `git-create-feature`). On `main` or prod, nothing touches the database.

## 4. Bronze table

Bronze is the file as sent, not the model: one column per header name.

- `postgres/01_create_schemas_and_tables.sql`: `CREATE TABLE IF NOT EXISTS dw_bronze.brnz_<dataset>`, with:
  - one `TEXT` column per header name, spelled as the file spells it: `ingest` refuses a header that is not these columns, each once, in any order.
  - `CONSTRAINT pk_brnz_<dataset> PRIMARY KEY (row_id)` and `INHERITS (dw_bronze.brnz_load_metadata_columns)`.
  - a column staging derives is not here (`journal_entries`' `absolute_position`, `local_date`), a column staging drops is (`room`, `bench`, `spot`).
- `data_build_tool/models/sources.yml`: the table, with a description (what the file is, one row per what).
- Applied to dev's database from the dev container (its `PG*` variables point at dev's; the script refuses any other database):

  ```bash
  psql -v ON_ERROR_STOP=1 -f postgres/01_create_schemas_and_tables.sql
  ```

  The next `up` would run it too (`postgres-init`).
- `IF NOT EXISTS` never changes a table that exists. While the header is still being settled on dev, a changed column list needs the table dropped by hand on dev first, with its test rows. Once the table is in prod, changing it is not covered yet.

Nothing else knows the dataset yet: `load_dataset` and `get_bronze_columns` list the datasets from the staging models (`airflow/dags/utils/datasets.py`), so the dataset appears in their dropdowns with step 7, after its table exists.

## 5. User files folder

Where the files are dropped: a folder named after the dataset, `<dataset>/`, in each environment's user files folder. The layout and its one exception, `journal_entries__legacy/`, are in `docs/CODING_STANDARDS.md` (User files).

- `user_files_dev/<dataset>/.gitkeep` and `user_files_prod/<dataset>/.gitkeep`: git keeps only the folders (`.gitignore`).
- The comments that list the folders: `docker/compose.yaml` (`x-user-files-mount`) and `docker/setup/01_setup_env.ps1` (twice).
- In the dev container the folder is `/user_files/<dataset>/`: the `file_path` of a load is relative to `/user_files`.
- A dataset a web app writes: nothing more, the webapps container mounts the whole folder, see [Written by a web app](#written-by-a-web-app).

## 6. Reference data

Only when a column must be one of a list (a room, a device), and only for a list that does not exist yet. Reuse an existing `ref_` when it fits: `plants_batches` checks against `ref_rooms`, `journal_entries` against `ref_devices` and `ref_absolute_positions`.

- `data_build_tool/seeds/seed_<name>.csv`: plain data, no yml, no tests.
- `models/ref/ref_<name>.sql` and `.yml`: a view of the seed (or of several combined), with every data test of the reference data.
- `models/gold/dim_<name>.sql` and `.yml`: a table selecting from its `ref_`, with its contract and primary key.
- Only part of a list (the flowering rooms) is a `relationships_where_with_context` test with a `to_condition` in step 7, not a view of its own.

## 7. Staging

The only code written for one source. `docs/CODING_STANDARDS.md` (Naming) holds the rules; the two existing models show them.

`models/staging/stg_<dataset>.sql`, CTEs in this order:
- a comment at the top: who writes the file, what is mapped, and that anything else fails a data test.
- `select_load`: `select * from {{ source("dw_bronze", "brnz_<dataset>") }} where {{ is_selected_load() }}`.
- `nullify_empty`: every column, `nullif(<column>, '')`; free text `nullif(trim(<column>), '')`.
- one CTE per mapping, named with a verb, with a comment saying why: `normalize_pp_number`, `reorder_dates` (`plants_batches`); `map_relative_position`, `assign_absolute_position` (`journal_entries`).
- a datetime: `assign_local_date`, the first 10 characters of the text, before the cast (`journal_entries`). The cast itself needs a zone that cannot be misread (`macros/cast_select.sql`).
- a `dd/mm/yyyy` date: reordered to ISO before the cast, as `reorder_dates`. `docs/REMINDERS.md` says this becomes a macro when a second dataset needs it: decide then.
- last: `{{ cast_select("<last cte>") }}`, which keeps only the yml's columns, cast to their types.

`models/staging/stg_<dataset>.yml`: every column the model returns, which can differ from bronze's, each with its `data_type` and no size (`text`, `numeric`). The contract is enforced, so the build fails on a column left out. Then the data tests, each with `config.meta.description`, the message the sender reads:
- on the model:
  - the row count: `dbt_expectations.expect_table_row_count_to_equal` or `_to_be_between`.
  - `unique_business_key_in_load_and_silver` and `warn_overwritten_rows`, which read the key from silver's yml (step 8). The key's fields are written in the description too: change both together.
  - other columns unique together: `unique_columns_in_load_and_silver`.
  - rules across columns: `elementary.expression_is_true_with_context` (with a `where:` when the rule holds for some rows only), `elementary.expect_column_pair_values_A_to_be_greater_than_B_with_context`.
- on each column:
  - `elementary.not_null_with_context` on every required column. A value that cannot be cast is null too, so its message names both: `ml is missing or not a whole number`.
  - a format: `elementary.expect_column_values_to_match_regex_with_context`.
  - a range: `dbt_utils.accepted_range`.
  - a link: `elementary.relationships_with_context` or `relationships_where_with_context` (`tests/generic/`).
- only tests that return whole rows, so a failure has its `row_id` and its place in the file (`docs/REMINDERS.md`, Observability).
- a threshold that is a rule of its own is a var in `dbt_project.yml`, named and commented (`unreliable_reading_max_ml`).

From here on the dataset is in the dropdowns of `load_dataset` and `get_bronze_columns`, from the next parse of their DAG files.

## 8. Silver

- `models/silver/slvr_<dataset>.sql`: one line, `select * from {{ ref("stg_<dataset>") }}  -- noqa: AM04`, with the same three comment lines as the others.
- `models/silver/slvr_<dataset>.yml`: descriptions, no types or tests, and `config.unique_key`, the business key, declared only here. The index on it comes from the folder's post-hook.

## 9. Gold

- `models/gold/dim_<dataset>` or `fct_<dataset>`, `.sql` and `.yml`:
  - the sql: import CTEs, one per `ref()`, then one CTE per step, left joined back on `row_id` (`docs/CODING_STANDARDS.md`, SQL style). Joins to the dims are left joins: a seed changed after the load must not drop the row.
  - the precision of the dataset reduced here, not earlier.
  - the yml: every column with its `data_type` (sized types allowed here), a description, `dbt_constraints.primary_key` on the business key, `dbt_constraints.unique_key` on `row_id`, `dbt_constraints.foreign_key` to each dim.
- An existing gold model that takes a column from the new dataset: check what reads it first, `dbt ls --select +exposure:<name>`.
- A new reader outside dbt: an exposure in `models/exposures.yml`, in the same change.

## 10. Build on dev

- `sqlfluff lint` on the new and changed models, and `dbt parse`.
- No `load_dataset` run queued or running, then a run of `setup_warehouse`: it creates the staging view, silver and gold empty, and rebuilds the rest of gold from silver. A `dbt build` by hand is unsupported.

  ```bash
  curl -s "$AIRFLOW_API_URL/dags/load_dataset/dagRuns?state=queued&state=running"
  curl -s -X POST "$AIRFLOW_API_URL/dags/setup_warehouse/dagRuns" \
      -H 'Content-Type: application/json' -d '{"logical_date": null}'
  ```

- Done when the run succeeds and `dw_bronze.stg_<dataset>`, `dw_silver.slvr_<dataset>` and the gold tables exist, empty.

## 11. Test loads on dev

One load at a time, each a file in `/user_files/<dataset>/`:

```bash
curl -s -X POST "$AIRFLOW_API_URL/dags/load_dataset/dagRuns" -H 'Content-Type: application/json' \
    -d '{"logical_date": null, "conf": {"dataset": "<dataset>", "file_path": "<dataset>/<file>.csv"}}'
```

| File | Expected | Where to look |
|---|---|---|
| the good sample | `published`, its rows in silver and gold | `ctl_loads__current`, the tables |
| the same file again | `refused_at_ingest`, loaded before | `ctl_failures__ingest` |
| a header with a column missing, extra or misspelled | `refused_at_ingest`, the header | `ctl_failures__ingest` |
| the header only | `refused`, the row count | `ctl_failures__load` |
| one bad value per rule: missing, not castable, out of range, not in the reference data, the key twice in the file | `refused`, one row per bad value, with its message | `ctl_failures__rows` |
| a row whose business key is already in silver | `published`, with a warning | `ctl_failures__rows`, `test_status = 'warn'` |
| the real bad files from intake | `refused`, for the reasons expected | all three |

```sql
select load_id, dataset, state, state_description from dw_control.ctl_loads__current order by recorded_at desc limit 5;

select load_record_number, field, source_value, test_status, test_description
from dw_control.ctl_failures__rows
where load_id = '<uuid>'
order by load_record_number;
```

You judge each message: does it tell the person who sent the file what to fix? Each test load stays in dev's bronze (append only). `reset_database` (dev only) empties dev's warehouse afterwards, if you want it clean.

## 12. Readers

- The gold tables in Excel or Power BI against dev's database (the ODBC data source, `docs/REMINDERS.md`).
- `refresh_gold`, before an OpenMetadata ingestion or a new Excel or Power BI model.

## 13. Docs

- `docs/GLOSSARY.md`: the terms (step 2), checked against what was built.
- `CLAUDE.md`, Data rules: a rule of the dataset that holds across the pipeline, as journal entries' business key, `n.a` and gold precision are there. Your OK first.
- `docs/REMINDERS.md`: what was parked on the way.
- This guide: what turned out wrong, under [Corrections](#corrections).

## 14. Commit, merge, release

- Commits only when you ask (the skill `git-commit`), then `git-merge-feature` into `dev`, and `git-release-to-prod` (`docs/GIT_STANDARDS.md`).
- On Windows, `docker/03_setup_prod.cmd`, never while a load runs: it builds prod's images from the release tag, `up` runs the DDL (the new bronze table), and `setup_warehouse` builds the new models.
- Claude does not touch prod.

## 15. First load on prod

The first real file in `user_files_prod/<dataset>/`, then `load_dataset` in prod's Airflow, and its state in `ctl_loads__current`.

## Written by a web app

A dataset a web app writes, as `journal_entries` by the drip and drain web app, adds the web app's side on top of steps 1 to 15. The folders and their rules are in `docs/CODING_STANDARDS.md` (Web apps), NiceGUI's own in `docs/NICEGUI_STANDARDS.md`; the paths below are from `python/src`:
- the web app's own folder, `<web app>/`: a new web app is a new folder with its `web_app.py`, which the server finds (`_shared/main.py`).
- the module that writes the file names its dataset, `DATASET` (`journal_entries/core/journal_entry/journal_entry_csv.py`), and the web app lists it in `DATASETS` (`<web app>/web_app.py`): the server reads its bronze columns as it starts, through the DAG `get_bronze_columns` (`_shared/core/warehouse/bronze_columns.py`), and the file is written in bronze's order.
- the file goes to the dataset's user files folder, `USER_FILES_MOUNT / "<dataset>"` (`<web app>/settings.py`), made when missing: the webapps container mounts the whole user files folder (`docker/compose.yaml`, the `webapps` service's `volumes`), so nothing there changes.
- the load is started through Airflow's API (`_shared/core/warehouse/load_dataset.py`), and the failures it reports shown row by row and field by field (`_shared/core/warehouse/failures_feedback_*.py`).

## Not covered yet

To work out when a dataset needs it, then added here:
- **A file that is not a csv**, such as Excel (`docs/REMINDERS.md`, Source 2): a parser next to `utils/ingestion/csv_file.py`, and a way for `load_dataset` to pick it: today every dataset is parsed by `csv_file.parse`.
- **A delivery other than the user files folder**, such as an API or a database: a fetch next to `user_files.read`.
- **A source whose faults are fixed in staging**, not refused (`docs/REMINDERS.md`, Source 3).
- **Changing a dataset already in prod**: a column added or renamed (bronze is `IF NOT EXISTS`, silver has `on_schema_change: fail` and `full_refresh: false`), a new business key (journal entries' on 2026-12-08). A deleted or renamed model leaves its relation behind (`docs/REMINDERS.md`).

## Corrections

What following this guide changed, newest first: the date, the dataset, the step, what was wrong.

- 2026-12-09, `grosens_readings`, step 1: the intake answers went to `.scratch/<dataset>/spec.md`, which git ignores. A dataset's decisions now go into `docs/<DATASET>.md` (the user's choice).
