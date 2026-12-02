# CLAUDE.md
A bronze/silver/gold data warehouse. Bad data never reaches silver: a load that fails its data tests is refused, and the file is fixed where it came from. Bronze is append-only, so a refused load stays there as a record of what arrived. Gold is where the data modeling happens.

## How to work
- One step at a time: make the change that was asked, report, and wait. Large multi-file changes in one go are not wanted.
- Files outside the repo are read only. Ask permission when one needs to change.

## Environment
- Windows tooling is minimal: most of the work happens inside docker containers.
- Usual setup: one window, the dev container (`.devcontainer/dev`), with Claude Code running inside it. Every tool (`dbt`, `python`, `ruff`, `sqlfluff`, `pytest`) is on `PATH` and works from any folder. There is no Docker inside: commands that need Docker are for the user to run on Windows.
- A library goes into its requirements file, never installed by hand (`pip install` in the dev container terminal): `docker/<image>/requirements-<venv>.txt`, one file per venv, named after it: `requirements-airflow.txt` and `-dbt` in `docker/pipeline/`, `requirements-webapps.txt` in its image's folder, and for a dev tool `docker/pipeline/requirements-tools.txt` (or `requirements-pytest.txt`).
- Only when working from Windows: in PowerShell, `psql -c` loses double quotes, so `"DataWarehouse"` arrives unquoted and fail or hit the wrong object. Run such statements through the Bash tool. In Bash, a container path (`--workdir /usr/app`) needs `MSYS_NO_PATHCONV=1` in front of the docker command.
- Running compose from Windows after a Dev Container was opened (or the other way round) can recreate the postgres container, because the two write the repo path as `C:\` and `c:\`. The data stays in the volume, but open connections (Excel, VS Code SQL tabs) drop. `--no-deps` avoids it for commands that do not need the database.

## Database and dbt
- On `dev` or a `feature-*` or `hotfix-*` branch, in a dev container, any command that affects the database is allowed. On `main` or in the prod stack, the database is not touched in any way.
- Use `dbt build`, not `dbt run`: dbt-postgres replaces a view by dropping the old one with `CASCADE`, so rebuilding a view alone silently drops every view on top of it.
- A package added to `packages.yml` means updating `package-lock.yml` too.
- A load is one file of one dataset, one run of the Airflow DAG `load_dataset` (`airflow/dags/load_dataset.py`), started by hand with the params `dataset` and `file_path` (relative to the user files folder, `USER_FILES_DIR`), one run at a time: `ingest`, `audit` (`stg_<dataset>` and its data tests), `publish` (`slvr_<dataset>+`, in the `publish` pool of one slot). `ingest` (`utils/ingest_csv.py`) refuses a file loaded before (by its sha256, unless that load `failed`), one pandas cannot parse, or one whose header is not `brnz_<dataset>`'s columns (each once, in any order), and otherwise copies every value as text into bronze, with a new uuidv7 as `load_id` and each row's place in the file as `load_record_number`, in one transaction with the load's `landed` row. `audit` and `publish` are one `dbt build` each (`BashOperator`): which model or test failed is in the task's log.
- A load's states are rows in `dw_control.ctl_loads`, append only, one per state, written only by the DAG (`utils/ctl_loads.py`): `landed`, then `accepted` or `refused`, then `published` or `failed`; a file `ingest` refuses has only `refused_at_ingest`. Its current state is its latest row. No build of a load reads it (only the `ctl_failures` views do): the DAG names the load, `--vars "{load_id: '<uuid>'}"` on `audit` and `publish` (a var, so the `load` folder parses the whole project once per load, a few seconds). Staging selects only that load (`macros/is_selected_load.sql`), and nothing without the var, so its data tests judge it alone and a file without rows is refused; silver is staging's rows unchanged, and a row replaces the one with the same `unique_key`, with a warning. `audit` leaves the load in the staging view and `publish` reads it from there. Every run ends its load; a load left open by an outage blocks only the same file sent again, until a person ends it, a `failed` or `refused` row added to `ctl_loads`. What failed in a load is in three views in `dw_control` (`models/control/`): `ctl_failures__rows`, one row per failing row (its `row_id`, the field, the value staging judged and the text the file sent), and `ctl_failures__load`, one row per test that judged the load as a whole (a row count, an error, a skip), both built on Elementary's tables (`dw_elementary`) and `ctl_loads`; and `ctl_failures__ingest`, one row per file `ingest` refused before any test (`refused_at_ingest`), with the reason it wrote in `ctl_loads.refusal_reason`.
- A dbt build outside Airflow is unsupported, and the code doesn't guard against one. The one exception is the setup build (below), until it moves into Airflow.
- What dbt writes lives in the `dbt-state` volume, dev and prod alike, one folder per role, each its own target and logs (`x-dbt-env` in `docker/compose.yaml`): in `/dbt-state/<RELEASE>/` (dev's release is `dev`), `setup-build`, `load` (the load DAG's builds), and `interactive` (any command that names no target: yours, dbt Power User's); and `/dbt-state/metadata-export` (`refresh_gold`'s gold build, for OpenMetadata and the ERD), shared by the releases. A script or DAG that runs dbt names its own target. The DAGs' builds read the project itself, so a new or changed model or test reaches their next run at once: never change one while a load runs. Never an `up` or `refresh_gold` while a load runs.
- A new database needs the DDL, then the setup build, then the first loads, in any order. The setup build is every model, the seeds and Elementary's tables, without the data tests declared in staging's yml, which judge a load: without a `load_id` var, staging is empty, so silver and gold are created empty and every relation exists before the first load. The setup scripts (`docker/02_setup_dev.ps1`, `docker/03_setup_prod.ps1`) end with it: `dbt build --selector setup` (`data_build_tool/selectors.yml`), one dbt process, so each schema is created once. Run the script again after a seed or a model changes, never while a load runs; in the dev container, `dbt build --selector setup` alone does the same.
- Gold's keys exist only for its readers (OpenMetadata, Excel, Power BI): nothing in the pipeline relies on them. dbt_constraints is on in every dbt run, its default (`dbt_constraints_enabled` in `dbt_project.yml`): a build drops the keys of each gold table it rebuilds, and adds back each key whose test ran in it and passed. A failed build can leave keys missing: `restore_keys` (a `dbt test` of every key test), in the load DAG after a failed `publish` and in `refresh_gold` after a failed gold build, adds them back. The DAG `refresh_gold`, started by hand before an OpenMetadata ingestion or a new Excel or Power BI model, rebuilds gold, which adds back its keys, and writes its results to `metadata-export`.

## Data rules
- `row_id` is the primary key of bronze and the only column shared between datasets, carried unchanged through the pipeline. Silver has no constraints, only an index on its business key. In gold a fact's primary key is its business key, `row_id` is a unique key, and every key is a dbt_constraints test (`docs/CODING_STANDARDS.md`).
- A datetime is text up to staging, which appends the `timezone` var (`Europe/Amsterdam`, from `TZ` in `docker/compose.yaml`) and casts it to `timestamptz`, to the microsecond. The cast accepts only a zone that cannot be misread (`macros/cast_select.sql`). A date without a zone is assumed `Europe/Amsterdam`: warn every time this assumption is not true.
- A `timestamptz` keeps the instant, not the zone the source sent it in. So staging also keeps the day as the source wrote it, `local_date`: the start of the text, taken before the cast. Every day in silver and gold is that one (journal entries: one reading per position per `local_date`, the plants batch of the day, the daily sheet), not `date_time`'s day in `Europe/Amsterdam`. The two are the same while the source is in Amsterdam.
- Empty string means null, and so does `n.a` (the `not_available` var), which `cast_select` makes null as it cannot be cast: a value the source did not take. In journal entries it is allowed only where `reading_status` says so. The decimal separator is `.`.
- Silver keeps the precision the source sends. Gold reduces it per dataset: for journal entries, `date_time` truncated to the second and decimals rounded to `numeric(4,2)`.

## Agent skills

### Coding standards
`docs/CODING_STANDARDS.md` holds the naming conventions and the programming style guide.

### NiceGUI standards
`docs/NICEGUI_STANDARDS.md` holds the rules for the NiceGUI interface. The full NiceGUI documentation is one JSON file, https://nicegui.io/static/sitewide_index.json: look an API up there, do not guess it.

### Git standards
`docs/GIT_STANDARDS.md` holds the branches (`main`, `dev`, `feature-*`, `hotfix-*`), the actions that move changes between them (features, releases, hotfixes) and the guardrails (git config, hooks, GitHub rulesets).

### Issue tracker
Issues and specs live as markdown files under `.scratch/<feature-slug>/` in this repo.

### Domain docs
One context: `docs/GLOSSARY.md` holds the domain modeling names. The glossary lives only there, never as a root `GLOSSARY.md`.
