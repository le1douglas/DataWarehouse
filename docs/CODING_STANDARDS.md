# Coding standards

How code in this repository is named and written. Domain terms are defined in `docs/GLOSSARY.md`; formatting is done by `sqlfluff` (config in `.sqlfluff`) and `ruff` (config in `pyproject.toml`) and is not repeated here.

## Which rules win

- In `python/src/webapps`, `docs/NICEGUI_STANDARDS.md` is NiceGUI's own standard and is followed as it is: where it and this file disagree, it wins (`logging`, not `print()`). This file adds only what NiceGUI leaves open: names, comments, queries.
- Everywhere else this file holds. `docs/NICEGUI_STANDARDS.md` is not edited to fit the project.

## Naming

- One name per dataset (`journal_entries`, `JournalEntries` in class names), spelled the same everywhere. The shape is `<layer prefix>_<dataset>__<detail>`: the step goes before the dataset, a detail of it (a test rule) after it.
- Schemas are `dw_<layer>`, with the full layer word and the same in every environment: each environment has its own database, so the name does not say which one. `dw_` is dbt's default prefix from the profile's `schema: dw`, and the hand-written DDL uses it too. Everything inside a schema, and everything that refers to it, uses the layer's prefix:

  | Schema | Prefix |
  |---|---|
  | `dw_bronze` | `brnz_` for the raw tables, `stg_` for the staging views |
  | `dw_silver` | `slvr_` for the datasets, `ref_` for the reference data |
  | `dw_seeds` | `seed_` |
  | `dw_gold` | `dim_` for the dimensions, `fct_` for the facts |
  | `dw_control` | `ctl_`, the tables only Airflow writes and the views of what failed in each load |

- A prefix never contains an underscore: the prefix ends at the first `_`, the detail starts at `__`. Prefixes do not need the same length.
- Tables and dbt models: `<prefix>_<dataset>` (`dw_bronze.brnz_journal_entries`, `slvr_journal_entries`). The dbt file name is the relation name; no `alias` and no `generate_alias_name` or `generate_schema_name` override. The folder decides materialisation and schema in `dbt_project.yml`.
- dbt sources are named after the schema and the table: `source("dw_bronze", "brnz_journal_entries")`.
- Every data test of a dataset lives in `models/staging/stg_<dataset>.yml`, next to its columns and types: the tests of its rows and of the file (shape, row count) alike, since staging holds the one load under audit. Use dbt_expectations, dbt_utils and Elementary's `_with_context` tests, which return whole rows: Elementary stores what a test selects. Severity `error` is the default, set for every data test in `dbt_project.yml`. A data test that only informs and must not refuse the upload, such as `warn_overwritten_rows`, sets `severity: warn` in its own config, with a comment that says why.
- Every data test sets `config.meta.description`, the message the user sees: it says what must be true of the value, and the value itself comes from the file.
- What failed or warned in a load is read from two views in `dw_control`, built in `models/control/` on Elementary's tables and `ctl_loads`. A test run goes to one or the other by what Elementary stored for it, not by the test's name:
  - `ctl_failures__rows`: the runs whose stored rows carry a `row_id`, one row per failing row, with the field, the value staging judged (`failing_value`), the text the file sent (`source_value`, from bronze) and both whole rows. A new dataset adds its bronze table to `collect_source_rows`.
  - `ctl_failures__tests`: every other run that did not pass, one row each: a file failure, a test that returns no `row_id`, an error (`error_message`) or a skip, with what the test returned (`test_output`).
  - `ctl_failures`, ephemeral, holds the columns the two share. A run belongs to a load through the `load_id` var, so a setup build, `refresh_gold` or a hand run is in neither view.
- The columns and types of a dataset are declared only in `models/staging/stg_<dataset>.yml`, every column with its `data_type`, next to its data tests. A type has no size: `text`, not `varchar(50)`; `numeric`, not `numeric(4,2)`. `cast_select` casts inside a `case`, which drops the size, so the view would not match its contract. A limit is a rule like any other: a data test in staging that reports the row, such as `length(strain) <= 50`. Gold may present sized types. Staging and gold enforce their contract for the whole folder in `dbt_project.yml`, so a model there fails to build until every column is declared with its type; silver has none. `stg_<dataset>.sql` is a hand-written CTE, the only per-source code, then `{{ cast_select("<cte>") }}`, which reads the model's own yml and casts every column except `row_id`: a value that cannot be cast becomes null and fails `not_null`. `stg_<dataset>.sql` selects only the load Airflow names, `where {{ is_selected_load() }}` (`--vars '{load_id: <uuid>}'`), and nothing without it. `slvr_<dataset>.sql` is `select * from {{ ref("stg_<dataset>") }}`, staging's rows unchanged: silver takes its types from staging, and `on_schema_change: fail` stops the build when they change. `slvr_<dataset>.yml` is documentation, descriptions with no types, plus one setting: `unique_key`, the business key, the only place it is declared. `unique_business_key_in_load_and_silver` (which takes no columns), `warn_overwritten_rows` and `unique_key_index` all read it from there. Any other set of columns that must be unique together is a `unique_columns_in_load_and_silver` test in the staging yml, with its columns written there; the business-key test is a wrapper of it. Data tests are used instead of constraints: silver has none. Its one index, on `unique_key`, is a plain one, for speed: `macros/unique_key_index.sql` creates it, and recreates it when `unique_key` changes. Nothing writes to the dbt layers outside `dbt build` (Airflow writes only `dw_control`), so a constraint would only repeat a test.
- Python: one class per file, file in snake case, class in PascalCase. Test files are `test_<module>.py`, with a name that is unique across `python/tests/`.
- Seeds: `seeds/seed_<name>.csv`, plain data with no yml and no tests. dbt infers each type, except `room`, which is `text` in every seed (`+column_types` in `dbt_project.yml`: dbt has no way to set every column at once, and a seed without that column logs a warning). A csv is named after what it holds (`seed_relative_position_values`). The reference data is one view per seed or combination of seeds in `models/ref/`, `ref_<name>` in `dw_silver`: it selects from the seeds (`ref_rooms`) or combines their rows (`ref_absolute_positions`), and its yml holds every data test of the reference data, written once. A part of a `ref_` is not a view of its own: a test against only some of its rows uses `relationships_where_with_context` (`tests/generic/`) with a `to_condition`, such as a plants batch's room against `ref_rooms` where `assigned_stage = 'flowering'`. Staging and silver test against the `ref_` models, gold publishes them: each `dim_<name>` is a table that selects from its `ref_`, with a contract (names and types), descriptions and its primary key, and no other data tests. Gold is the only layer the readers use, so a `dim_` exists even when it equals its `ref_`; it is free to reshape it, and staging and silver never depend on gold. A fact's key, nulls and ranges are guarded by the staging tests of its dataset; in gold its primary key is its business key, and its `dbt_constraints.foreign_key` tests point at the dimensions. Silver has no foreign key to a `ref_`: a view has no constraints, and recreating a table drops every foreign key pointing at it with `CASCADE`, and an incremental silver never creates its constraints again. Instead the `relationships` test is on staging and judges the load: a load is judged once, so a row removed from a seed later does not fail rows already in silver. The gate into silver is Airflow running `publish` only after the audit passed, not dbt skipping a model after a failed test, so silver needs no `-- depends_on` on the `ref_` models. After a seed change, run the setup script again, or `dbt build --selector setup` in the dev container (the seeds and every model, without the data tests of a load), never while a load runs: it rebuilds gold from silver, so every dim and fact takes the change at once. The setup build drops and creates every seed (`+full_refresh: true` in `dbt_project.yml`), so a changed type needs nothing more.
- Constraints: in the hand-written DDL, primary key `pk_<table>` (`pk_brnz_journal_entries`). A dbt model's keys are tests of the dbt_constraints package in its yml, never `constraints:` in a contract: `dbt_constraints.primary_key`, `dbt_constraints.unique_key` and `dbt_constraints.foreign_key`. The package is on in every dbt run, its default (`dbt_constraints_enabled: true` in `dbt_project.yml`): before a build it drops the keys of each gold table the build rebuilds, and the foreign keys of other tables pointing at it; after the build it adds the constraint of each test that ran in it, passed and is missing, named `<table>_<columns>_pk`, `_uk` or `_fk`. A failed publish can leave keys missing: the load DAG's `restore_keys` (`airflow/dags/load_dataset.py`), a `dbt test` of every key test, adds them back, and so does the DAG `refresh_gold`, started by hand. Nothing in the pipeline relies on the keys. Only gold has dbt constraints, so OpenMetadata, Excel and Power BI see real keys: the primary key of a `dim_` is its natural key, of a `fct_` its business key, where `row_id` is a unique key. Silver has no constraints. Nothing refers to the generated names.
- Readers of gold: every reader outside dbt (an app, an Excel sheet) is an exposure in `models/exposures.yml`, `depends_on` each model it reads, with `owner: {name: dw}`. That is the data contract between the warehouse and the reader: a reader that starts reading a model adds it in the same change, and `dbt ls --select +exposure:<name>` lists what a change to the warehouse can break.

## SQL style

- dbt models: small CTEs joined back together, not a chain where each CTE carries every column forward with `select *`:
  - First, one import CTE per `ref()`, named after the model it reads (`journal_entries`, `plants_batches`).
  - Then CTEs named with a verb (`assign_room`, `assign_dates`), each doing one thing, with a lowercase `--` comment saying why. Each one returns `row_id` and only the columns it adds. It can build on another one, as `assign_plants_batch` reads `assign_room`.
  - The final select starts from the import CTE, left joins each of these CTEs on `row_id`, so no row is dropped, and lists its columns explicitly, so helper columns are not exposed. Every column there has an `as`, even when the name does not change (`assign_load.dataset as dataset`), so the output's names read in one column. Inside a CTE `as` is optional. sqlfluff's `aliasing.self_alias.column` is off for this (`.sqlfluff`).
  - Each of these CTEs must return at most one row per `row_id`, or the join repeats the row.
- Do not repeat logic across CTEs: compute a value once and reuse it.
- Repeated column lists go in a Jinja `{% set %}` list and a loop.
- `postgres/*.sql` (hand-written DDL): uppercase keywords, `CREATE ... IF NOT EXISTS`. These scripts are not formatted by any tool.
- `sqlfluff` is the only SQL tool, linter and formatter: do not add another formatter next to it. The scripts in `postgres` are not formatted by any tool.


## Python style

- Comments are lowercase `# ` lines above the code they explain.
- Database errors are caught per exception type, printed with context, and re-raised.
- A function used only inside its module starts with `_`.

## Webapps

The NiceGUI app in `python/src/webapps`, the home of the data collection programs, an empty page for now.
