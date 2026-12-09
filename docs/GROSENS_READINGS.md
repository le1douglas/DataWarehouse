# GroSens readings

Status: spec agreed 2026-12-09 (steps 1 and 2 of `docs/ADDING_A_DATASET.md` done, bronze's columns agreed). The web app
built 2026-12-09, then the warehouse up to silver the same day (bronze, the user files folders, staging, silver), built
and tested on dev; gold not yet: see [Where it stands](#where-it-stands-2026-12-09) and [Next steps](#next-steps). The dataset is `grosens_readings`, and so
is its web app, `python/src/grosens_readings/`: a web app and the dataset it writes have the same name.

## What the repo already says

- The growers' daily sheet, `fct_journal_entries__daily` (one row per room per day), has GroSens columns per side,
  placeholders until this dataset arrives (`.scratch/journal-entries-daily/spec.md`, decisions of 2026-11-16):
  `<side>_grosens_ec_low`, `_ec_high`, `_wc_low`, `_wc_high`, `text`, null for now.
- A web app shell: an empty page at `/grosens_readings`, `DATASETS` empty (`python/src/grosens_readings/web_app.py`).
- The dataset is written by our own web app, as `journal_entries`: anything off is an upstream fault, refused. The app's
  side follows [Written by a web app](ADDING_A_DATASET.md#written-by-a-web-app).

## The source

- GroSens measures EC (mS/cm) and water content, WC (%), in the blocks. Each side of a flowering room has 3 sensors:
  `left` on benches 1, 2, 3, `right` on benches 5, 6, 7. What is recorded is the min and the max over the day of the
  average of the side's 3 sensors.
- A person reads the values by hand off GroSens and types them into the grosens_readings web app, which writes the
  csv. The same kind of user as the drip and drain web app's.
- At any time of the day, as min and max cover the whole day, and always on the day itself, never the next: the day is
  the `local_date` of the submission. No batches: usually every room at once, but not necessarily.
- A day can have every room, some, or none.

## The data

- Grain, from the csv to gold: one row per flowering room and room side. Bronze holds every submission's, silver and
  gold one per room side and local date. Only `fct_journal_entries__daily` pivots the sides.

  | layer | one row per | |
  |---|---|---|
  | csv, bronze | room side, per submission | append only: a day sent twice is there twice |
  | staging | room side, of one load | `local_date` derived, values cast |
  | silver | room side, local date | the day's latest submission |
  | `fct_grosens_readings` | room side, local date | rows with at least one value only, rounded |
  | `fct_journal_entries__daily` | room, day | the sides pivoted |

- Every file has every flowering room side, 40 rows, empty ones included: an empty row is a side sent with no value
  that day. It reaches silver, so it replaces that side's earlier row of the day; gold drops it.
- Values: any may be empty, in any combination, but `ec_min` and `ec_max` both or neither, and separately `wc_min` and
  `wc_max` both or neither. Every value from 0.01 to 99, min at most max (the user's choice of 2026-12-09, so gold's
  `numeric(4,2)` holds every value, rounded, and never shows `0.00`; it replaced WC below 100 and EC with no upper
  bound, then above 0 and below 99).
- Any number of decimals typed. Silver keeps what the file sends (CLAUDE.md, Data rules), gold rounds to 2: EC
  and WC `numeric(4,2)`: from 0.01 to 99, a value rounds to at least 0.01 and at most 99.00.
- Rooms: flowering rooms only (`assigned_stage = 'flowering'` in `ref_rooms`).
- Business key: room, room side, local date. Sent again the same day: the newest row replaces the whole row, even with
  fewer values (what it lost stays in bronze), with a warning. A day submitted again replaces every row of it: the load
  dialog says so, such as 18 rows replaced, which is what the user expects.
- A day skipped: no file, nothing in bronze, silver or `fct_grosens_readings`. `fct_journal_entries__daily` still has the
  day from its date spine, its GroSens columns null. A day sent with 40 empty rows looks the same in gold.

### Data tests (staging)

- the file: exactly 40 rows (20 flowering rooms × 2 sides). A change to the flowering rooms changes this and the web
  app's list, by hand (accepted 2026-12-09)
- the business key unique in the load, and `warn_overwritten_rows`
- `room` a flowering room, `room_side` `left` or `right`, `date_time` present
- `ec_min` and `ec_max` both or neither, the same for WC
- every value from 0.01 to 99
- `ec_min <= ec_max`, `wc_min <= wc_max`

Together, 40 rows, the unique key and the room test mean every room side once.

## The output

- `fct_grosens_readings`, a fact of its own (Kimball) at the atomic grain: one row per room side and local date with
  at least one value. Primary key `local_date, room, room_side`, `row_id` unique, foreign key `room` to `dim_rooms`.
  The day only, `local_date`: no `date_time` (the user's choice, 2026-12-09), as it is when the web app submitted, not
  when GroSens measured.
- `fct_journal_entries__daily` takes its GroSens columns from it, renamed `<side>_grosens_ec_min`, `_ec_max`,
  `_wc_min`, `_wc_max`, typed as in the fact instead of the `text` placeholders. The Excel sheet that reads them by name
  (`models/exposures.yml`) is changed with it.
- Messages: the person at the web app fixes a refused file, as for journal entries.

## Names (step 2)

The csv header, so bronze's columns, in this order:

| column | what | example |
|---|---|---|
| `date_time` | when the day was submitted, with its offset, stamped by the web app on every row | `2026-12-09T14:05:12+01:00` |
| `room` | a flowering room | `1.30` |
| `room_side` | `left` (benches 1 to 3) or `right` (benches 5 to 7) | `left` |
| `ec_min`, `ec_max` | the min and max EC of the day, mS/cm | `2.4`, `3.15` |
| `wc_min`, `wc_max` | the min and max WC of the day, % | `48.5`, `61` |

- `min` and `max` from the file to Excel, not the placeholders' `low` and `high`.
- `room_side`, not `side`: the glossary keeps side out of the relative position (left or right on a bench); this is
  half a room. Not `horizontal` either, which is the bench's.
- The terms are in `docs/GLOSSARY.md`, GroSens readings.

## Web app design

Modelled on `journal_entries` (`python/src/journal_entries/`), simpler: no pen, no walk, no review page of its own.

### One page, `/grosens_readings`

- The status bar: Back to the home page at its left, `GroSens readings` and the day in its center, Submit at its right.
- A grid (AG Grid, as the review grid of journal entries), the day's draft as it is: one line per room side, the csv's
  rows, 40 lines. `room`, `room_side`, `ec_min`, `ec_max`, `wc_min`, `wc_max`; room and room side greyed out. The
  flowering rooms in the order of `seed_rooms.csv` (the morning rooms, then the afternoon ones), each `left` then
  `right`.

  ```
  room  room_side  ec_min  ec_max  wc_min  wc_max
  1.30  left       2.4     3.15    48.5    61
  1.30  right      2.5     3.2
  1.29  left
  1.29  right
  ```

- Each cell edited in place, written at once. Nothing checked (staging judges), but a cell takes only digits and one
  decimal separator, `,` or `.`, and at least one digit (a separator alone is refused, the user's choice of
  2026-12-09): a `,` becomes `.` without a word (the separator staging reads; a Dutch keyboard's
  number pad types `,`), anything else leaves the cell as it was. The one thing the app maps (the user's choice,
  2026-12-09).
- The rooms: the app's own list, `FLOWERING_ROOMS` in `settings.py`, kept by hand in step with the seed, as the walks'
  rooms are (`journal_entries/settings.py`).

### The day's draft

- One per day, `WORK_IN_PROGRESS_MOUNT/webapps/grosens_readings_<yyyy-mm-dd>.csv`, as the walk's: it outlives a refresh,
  another tab and a restart. The page opens today's, made with its 40 rows, empty, when missing: a new day starts
  empty, and an earlier day's draft is never shown.
- Its format is the submitted file's (bronze's columns), `date_time` empty until submitted. A line of the grid is a row,
  found by its room and room side.
- Kept after a published load: the grid shows the whole day, what was submitted and what is typed since.

### Submit

- Copies the day's draft, every row, `date_time` stamped now, to the dataset's user files folder,
  `USER_FILES_MOUNT/grosens_readings/<yyyy-mm-dd>.csv`, overwriting the day's file: no question, the grid shows what
  it replaces.
- Then the load through Airflow (`_shared/core/warehouse/load_dataset.py`), in the load dialog, one at a time for the
  app, found again by a page opened while it runs: the `Submission` of journal entries.
- Published: the dialog says so, with the rows replaced. The grid stays as it is.
- Refused: the load's failures of the file above the grid, its failures of rows on the grid's cells
  (`_shared/core/warehouse/failures_feedback_*.py`), the file's row found by its room and room side. Fixed in place,
  then submitted again.

### Code

- `grosens_readings/core/`: the day's csv, `grosens_readings_csv.py` (`DATASET`, the columns, the rows, the typed
  value's rule, `read_typed_value`), and the submission, `grosens_readings_submission.py`, a subclass of the shared
  `Submission`. No UI, so tested without a browser.
- `grosens_readings/pages/home/`: the page, `home_page.py`, and its grid, `ui/readings_grid.py`.
- Shared with journal entries since 2026-12-09: `_shared/core/warehouse/submission.py` (a file's load, its steps, one
  load per key at a time; journal entries' is `WalkSubmission`, `core/walk/walk_submission.py`), and in `_shared/ui/`
  the load dialog, the report box and the failure tooltip, moved from `journal_entries/pages/walk_review/ui/`.
- The csv's columns are bronze's: `get_csv_columns()` reads `bronze_columns.get(DATASET)`, as journal entries' does,
  and `DATASETS = (DATASET,)` in `web_app.py`, so the server reads them as it starts and stops when there are none
  (since 2026-12-09; until bronze existed, the app kept its own list, `CSV_COLUMNS`).
- Choices made while building (2026-12-09), not in the design above: the grid's headers are the csv's names, not AG
  Grid's capitalized ones; `date_time` is stamped on the submitted file only, to the second, the draft keeps it
  empty; a page left open past midnight refuses Submit (its draft is of another day than its `date_time` would be),
  open the page again; a refused cell is put back by the server, so the text typed shows for a moment.

## Where it stands (2026-12-09)

Done, on branch `feature-1-2-0`, with this spec, not committed:
- the web app shell renamed from `python/src/grosens/` to `python/src/grosens_readings/` (folder, url, imports,
  docstrings) and in `docs/CODING_STANDARDS.md` (Web apps)
- `docs/GLOSSARY.md`: the section GroSens readings (GroSens, GroSens reading, Room side, Water content)
- the shared submission and UI moved (Code above), journal entries' behaviour unchanged
- the web app, steps 1 and 6 but the warehouse: the page, the grid, the day's draft, Submit and the load. Checked in
  Chrome on dev (40 rows, `2,4` written `2.4`, `abc` refused), and the Submit flow in NiceGUI's simulated user against
  a fake Airflow (refused: report box, cells and row highlighted; published: rows replaced, highlights gone)

Done since, the same day, on `feature-1-2-0`, not committed (the warehouse up to silver, Next steps 2 to 5):
- bronze: `dw_bronze.brnz_grosens_readings` in `postgres/01_create_schemas_and_tables.sql` and `sources.yml`, applied
  to dev's database
- the user files folders, `user_files_dev/grosens_readings/` and prod's, with their `.gitkeep`, and the lists of folders
  in `docker/compose.yaml`, `docker/setup/01_setup_env.ps1` and `docs/CODING_STANDARDS.md` (User files)
- staging, `stg_grosens_readings.sql` and `.yml`: `nullify_empty`, `assign_local_date`, the data tests of the spec. The
  messages are Claude's draft, confirmed by the user (see the implementation log)
- silver, `slvr_grosens_readings.sql` and `.yml`, `unique_key: [local_date, room, room_side]`
- `setup_warehouse` run on dev, then test loads on dev, each as expected (implementation log)

Done since, the same day: the web app's switch to bronze (Next steps 6), checked from the dev container
(`bronze_columns.read_at_start` returned bronze's 7 columns from dev's Airflow). Not yet seen in the `webapps` container:
it reads them once it is restarted.

Done since, the same day: `fct_grosens_readings` (Next steps 7, its first half), built on dev by `setup_warehouse`: 36
rows of silver's 40 (the 4 empty ones dropped), its primary key, `row_id` unique key and foreign key to `dim_rooms`
added by dbt_constraints.

Done since, the same day: the daily sheet (Next steps 7, its second half), `fct_journal_entries__daily` with the three
pivots and its GroSens columns `<side>_grosens_ec_min` to `_wc_max`, `numeric(4,2)`, from `fct_grosens_readings`. Before
the switch, the new model compiled and compared with the table of the old one on dev: the journal entries columns equal,
`except all` both ways, 120 rows (20 of them measured); every row of the fact in the sheet. Then built by
`setup_warehouse`, its keys added. The Excel sheet reads the new names since, changed by the user.

Next steps 8, the same day: test loads through gold on dev (`test_10`, `test_11` in the implementation log), the docs of
the guide's step 13 (the glossary checked, unchanged; two reminders in `docs/REMINDERS.md`; `CLAUDE.md` unchanged:
GroSens' rules are its own, in this spec, and its Data rules name one dataset as an example). Not done: the first
Submit from the web app through the `webapps` container; the corrections to `docs/ADDING_A_DATASET.md`, waiting for the
user.

Since 2026-12-09 the `webapps` service binds the whole user files folder (`docker/compose.yaml`), not one bind per
dataset: Submit makes `grosens_readings/` when missing, and it reaches Airflow once the webapps container is
recreated.

## Next steps

One at a time, a report after each, the user's OK before any change that is not a doc (CLAUDE.md, How to work). The
order agreed 2026-12-09, the web app first.

1. Done: the page and its grid, and the shared UI moved.
2. Done: bronze (guide step 4): `dw_bronze.brnz_grosens_readings` in `postgres/01_create_schemas_and_tables.sql`, `TEXT`
   columns `date_time, room, room_side, ec_min, ec_max, wc_min, wc_max` (agreed), the source in `sources.yml`, applied to
   dev's database.
3. Done: user files folder (step 5): `user_files_dev/grosens_readings/.gitkeep` and prod's, the comments that list the
   folders. No bind: the `webapps` service mounts the whole folder.
4. Done: staging (step 7): `stg_grosens_readings`, `assign_local_date`, the data tests above, their messages confirmed.
5. Done: silver (step 8): `slvr_grosens_readings`, `unique_key: [local_date, room, room_side]`.
6. Done: the web app, its columns from `bronze_columns` and `DATASETS = (DATASET,)` since 2026-12-09 (Code above).
7. Done but the Excel sheet: gold (step 9): `fct_grosens_readings`, then the GroSens columns of `fct_journal_entries__daily` renamed and typed;
   the user changes the Excel sheet. The user asked (2026-12-09) to check `dbt_utils.pivot` and `unpivot` for the daily
   sheet; Claude's reading of dbt_utils 1.4.1:
   - `pivot` fits GroSens: one call per value, on `room_side`, `values` `['left', 'right']`, `agg` `any_value`,
     `then_value` the value's column, `else_value` `null`, `suffix` `_grosens_<value>`, `quote_identifiers` false
     (it quotes the aliases by default)
   - `pivot` could replace journal entries' own loop too, on one column made of horizontal and vertical
     (`left_drip`), but its default values (`reading_status` `missing`) then need a step of their own: `pivot` writes
     the alias, so nothing can wrap a `coalesce` around it
   - `unpivot` does not fit: nothing in the sheet goes from columns to rows, and it reads its relation's columns from
     the database as it compiles, one type for every value
   - the user's choice: three pivots, all `dbt_utils.pivot`. GroSens on `room_side`; journal entries in two, drip and
     drain, then side, from a spine of every side, drip and drain per room and day, its defaults (`reading_status`
     `missing`) set before the pivots. Checked against the current sheet with `except` both ways before it is replaced
   - the spine is the 4 combinations of side and drip or drain, not `dim_absolute_positions`: a flowering room has 14
     positions per side and drip or drain (benches and depths), so a spine of positions would add a `missing` that
     `any_value` could pick over the reading
8. Build and test loads on dev (steps 10 and 11), docs (step 13), and corrections to `docs/ADDING_A_DATASET.md` where
   it turned out wrong.

The guide's step 3 asks for a branch `feature-<name>` from `dev`: the user chose to keep working on `feature-1-2-0`
(2026-12-09).

## Implementation log

What building this dataset showed about `docs/ADDING_A_DATASET.md`, kept as it happens and turned into corrections of
the guide (its Corrections section) at step 8 above. Newest last. Each session: what was done, what went unexpectedly,
what took a detour, the stops for the user's answer, what was decided without asking, and what the guide could say.

### 2026-12-09: the web app, before the warehouse

Done in one session, by Claude, on `feature-1-2-0`, nothing committed: the shared UI moved to `_shared/`, then the
page, the grid, the day's draft and Submit, tested without a warehouse. The user's order: web app first, warehouse
after, "unstopped until the web app is finished, except the writing to the real warehouse".

#### Went unexpectedly

1. **The move was not a move.** The spec asked to move the load dialog, report box and failure tooltip to
   `_shared/ui/`. But `LoadDialog` imports journal entries' `Submission`, so the submission had to be split too: its
   load, steps and one-load-at-a-time into `_shared/core/warehouse/submission.py`, the walk's part kept as
   `WalkSubmission`. One class per file, so `submission.py` became `walk_submission.py`, and the journal pages' imports
   changed with it. Bigger than "a change of journal entries' code of its own".
2. **The server will not start for a dataset without bronze.** Listing the dataset in `DATASETS`, as the guide says,
   makes the server read its bronze columns from Airflow as it starts, and stop when there are none. With no bronze
   table, the app keeps its own column list (`CSV_COLUMNS`) and `DATASETS` stays empty, to be switched later: a
   temporary list and a step more, only because bronze came after the app.
3. **Submit needed a bind the spec had put later.** The `webapps` container mounted one folder per dataset, so a
   Submit would have written the file inside the container. The spec had that bind in step 3, after the web app.
   Found while reporting, then replaced by one bind of the whole folder (the user's choice): a new dataset now changes
   nothing in compose.
4. **Submit cannot be pressed on dev.** With no bronze table, Submit starts a real load, which `ingest` refuses and
   records in dev's `ctl_loads`, the "writing to the real warehouse" the user ruled out. There is no dry run.
5. **AG Grid's defaults.** It capitalizes the headers (`Ec_min`), and 6 columns at their default width overflowed the
   page. Fixed with `headerName` and `flex: 1`. Journal entries' review grid has the same capitalized headers.
6. **The browser.**
   - Chrome reaches only the `webapps` container, `localhost:8080`. Ports in the dev container are not forwarded, and
     `localhost:8091` turned out to be Airflow's.
   - Screenshots of the grid page timed out ("renderer frozen") again and again while JavaScript in the page still
     ran; a new tab helped once. One batch of actions lost its connection mid-way.
   - AG Grid draws only the rows in view: 24 of 40 in the DOM.
7. **The dev container.** No `pkill` or `ps`. A loop over `/proc` to stop the test servers matched its own shell's
   command line and killed it (harmless, the servers stopped too).
8. **NiceGUI's test client.** `pytest-asyncio` is not installed, so the `user` fixture could not run. `user_simulation`
   with a main file that calls `ui.run` failed ("ui.page cannot be used in NiceGUI scripts when UI is defined in the
   global scope"). It worked with no main file, the pages imported inside it.
9. **The container's recreate command is written nowhere.** It had to be put together from
   `docker/setup/02_setup_dev.ps1`:
   `docker compose -f docker/compose.yaml -f docker/compose.dev.yaml up -d --no-deps webapps`, from the repo root, on
   Windows.

#### Out of the way, for something that should be simple

- **Testing Submit** took a fake of Airflow's REST API (FastAPI: a refused report, then a published one), a second
  copy of the app, then NiceGUI's simulated user in a plain `asyncio` script, all in the scratchpad, with three
  failed tries first (the port taken, the port not forwarded, the fixture). A test of "Submit shows the failures"
  should be one command.
- **Seeing the grid** after an edit: through JavaScript reading the cells, as screenshots failed.
- **Reading back what an edit wrote**: the draft on disk, from the dev container, as the page cannot show it.
- **Stopping background processes** without `pkill`: a loop over `/proc`.
- **Checking the new bind** after the container was recreated: not possible. The dev container has no Docker and no
  way into the `webapps` container, and a Submit is ruled out. Still unchecked: the first Submit after bronze shows it.
- **Cleaning up**: the draft written by the Chrome test was deleted from dev's work-in-progress volume, so the user's
  page started empty again.

#### Order of operations: what would have gone better

- **Bronze and the user files folder before the web app.** Bronze is one agreed `CREATE TABLE`. With it on dev's
  database, the app reads its columns from bronze from the start: no temporary `CSV_COLUMNS`, no later switch, and the
  server starts with `DATASETS` filled. Its bind (now none) belongs before any code that writes a file.
- **Staging before the first real Submit**, even a first draft of it: then a Submit on dev is a real end-to-end test
  that ends refused or published, instead of a load refused at ingest. A dev load is allowed (CLAUDE.md); only the
  user's rule for this session ruled it out.
- **The shared move as its own step, planned with what it drags along** (here the submission split), not as a
  question asked before step 1.
- **The web app's open questions in the design**, before code (see the decisions below).
- Suggested order for a dataset a web app writes: intake and names (steps 1 and 2), bronze and the user files
  folder (4 and 5), any move to `_shared/`, the web app against bronze, staging (7), a first Submit on dev, then
  silver, gold and the rest.

#### Stops for the user

1. **Before step 1, as the spec required:** move the shared UI now, before step 6, or not at all? Answer: move it
   first, then continue without stopping until the web app is done, the warehouse excepted. That answer replaced
   CLAUDE.md's one-step-at-a-time for the session, and is why the rest went through without a report between steps.
2. **The bind:** the user asked why a new dataset needs a bind. Claude laid out one bind per folder against one of the
   whole folder, recommended the whole folder, and asked before changing `docker/compose.yaml` (not a doc). Answer:
   the whole folder.
3. **Recreating the container:** only the user can, on Windows. The command was asked for, then run by the user.
4. A question from the user, not a stop: whether the user files' csv exists before Submit. It does not, the draft is
   in the work-in-progress volume. The guide names neither file.

#### Decided without asking

Each within the user's "continue unstopped", written in Code above, confirmed by the user, 2026-12-09, unchanged:
- the grid's headers as the csv's names, the columns sharing the width
- `date_time` stamped on the submitted file only, to the second (journal entries' to the microsecond); the draft
  keeps it empty
- a page left open past midnight refuses Submit (its draft is of another day than its `date_time`)
- a refused keystroke put back by the server, so the text typed shows for a moment; `2.` let through, `.` alone
  too until the warehouse session, refused since (the user's choice)
- no tests in the repo (tests on hold): the simulated-user test stays in the scratchpad
- the user files folders (`.gitkeep`) not made: spec step 3, not the web app
- the files kept as named: `grosens_readings_csv.py`, `grosens_readings_submission.py`, `pages/home/ui/readings_grid.py`

#### What the guide could say

- Make the web app a numbered step, placed after bronze and the user files folder, and say what it needs from them.
- Say when a dataset goes into `DATASETS`: once its bronze table is on the database the server's Airflow reads.
- List what a new web app reuses (`Submission`, `LoadDialog`, `LoadReportBox`, `FailureTooltip`, the
  `failures_feedback_*` modules) and what it writes itself: its csv module (columns, rows, format), its `Submission`
  subclass (the file's name and how it is written, its key), its grid (the row id from the business key, mirrored in
  JavaScript by `getRowId`; a failure's `load_record_number` is the row's place in the submitted file).
- Name the two files: the draft in the work-in-progress volume, written on every edit, and the submitted file in the
  user files, written by Submit, which the load reads.
- Add to the intake for a web app: how precise `date_time` is, which day a submission belongs to, what a refused
  keystroke does, the grid's headers.
- Give the recreate command, for a change to the `webapps` service.
- A test step for the web app: in Chrome on dev for the page and the edits; for Submit, a real load on dev once
  staging exists, or the simulated user against a fake Airflow, kept as a shared test helper once tests are allowed.
- Tool notes for whoever builds the next one: read an AG Grid through the DOM when screenshots stall, and count its
  rows from `rowData` or the file, not the DOM.
- Corrections entry still to write: the bind (step 5 and Written by a web app), already corrected in the guide.

### 2026-12-09: the warehouse up to silver

Done in one session, by Claude, on `feature-1-2-0`, nothing committed: Next steps 2 to 5 (guide steps 4, 5, 7, 8), then
the guide's steps 10 and 11 for them, while the user was away. The user's words: "continue with the implementation
until silver is done, try to do it in one shot and report back at the end", no browser. That replaced CLAUDE.md's one
step at a time, and the spec's "each message's wording asked", for the session.

#### Test loads on dev

Files written by a script into `user_files_dev/grosens_readings/` (`test_0*.csv`, kept there, ignored by git), each
loaded through `load_dataset`, one at a time:

| File | Result |
|---|---|
| `test_01_good.csv`, 40 rows, the last 2 rooms empty | `published`, 40 rows in silver, empty rows kept, decimals as sent (`3.105`) |
| `test_02_resubmit.csv`, the same day later, fewer values | `published`, 40 replaced, 40 `warn_overwritten_rows` warnings; the rows with fewer values kept fewer |
| `test_03_bad_values.csv`, one bad value per rule | `refused`, 11 tests on 12 rows, each on its own row and field (below) |
| `test_04_header_only.csv` | `refused`, the row count |
| `test_05_39_rows.csv` | `refused`, the row count |
| `test_06_bad_header.csv`, `side` for `room_side` | `refused_at_ingest`, the header |
| `test_01_good.csv` again | `refused_at_ingest`, loaded before |
| `test_09_below_99.csv`, after the limit became below 99: `ec_max` 99, `ec_max` 98.999, `wc_max` 99 | `refused`, on rows 1 and 3 only, each on its field; 98.999 passed |
| `test_10_gold_new_day.csv`, gold built: 2026-12-10, 1.30 left every value (3 decimals), 1.30 right WC only, the rest empty | `published`; in `fct_grosens_readings` 2 rows, rounded half up (`48.125` → `48.13`), the right side's EC null; the same in the daily sheet's row 1.30, 2026-12-10 |
| `test_11_gold_resubmit.csv`, the same day: 1.30 left empty, 1.30 right every value | `published`, 40 replaced; 1.30 left gone from the fact and null in the sheet, 1.30 right's new values; gold's keys there after both |

`test_03_bad_values.csv`, row by row: `ec_max` empty with `ec_min` there; `wc_min` empty with `wc_max` there;
`ec_min` 0; `wc_max` 100.5; `ec_min` above `ec_max`; `wc_min` above `wc_max`; room 0.14, a mother room; room side
`middle`; `date_time` without an offset; `ec_min` `abc`; one room side twice (both rows). Silver unchanged by each
refused load.

#### Went unexpectedly

1. **A `:` in a yml description breaks the parse.** `ec_min is missing ..., while ec_max is there: type both or
   neither` is a yml mapping, not text: rewritten with parentheses. The existing descriptions avoid `: ` by luck or habit;
   the guide could say so.
2. **WC's range was two tests.** `dbt_utils.accepted_range`'s `inclusive` is for both ends, and WC was above 0 but at
   most 100: one test `min_value: 0, inclusive: false`, one `max_value: 100`, two messages. The user then ruled 100
   out (the sensor never returns it): one test per column, both ends excluded.
3. **sqlfluff fails every staging model the same way**: indentation (LT02) and ST06 on the derived column, on
   `stg_journal_entries` and `stg_plants_batches` too. The new model adds nothing else. The guide's step 10 says lint,
   not that the existing models do not pass.

#### Decided without asking

Each confirmed by the user, 2026-12-09, unchanged:
- **The messages**, drafted on journal entries' and plants batches' wording:
  - `the file must have 40 rows (20 flowering rooms with 2 room sides each)`
  - `another GroSens reading in this file has the same local_date, room and room_side`
  - `date_time is missing, not a date and time, or has no timezone offset`
  - `room is missing`, `room is not a flowering room in seed_rooms`
  - `room_side is missing`, `room_side is not left or right`
  - `ec_min is missing or not a number, while ec_max is there (type both or neither)`, and the same for `ec_max`,
    `wc_min`, `wc_max`
  - `ec_min must be above 0`, the same for `ec_max`; `wc_min must be above 0 and below 100`, the same for `wc_max`
    (one test, since 100 is ruled out)
  - `ec_min cannot be bigger than ec_max`, `wc_min cannot be bigger than wc_max` (the user's wording, 2026-12-09)
- **Both or neither as a conditional `not_null` on each value** (`where: "ec_max is not null"`), not one model-level
  expression: the failure names the missing cell, so the web app highlights it, and it also catches a value that is not
  a number while its pair is there (`abc`).
- **min at most max as `expect_column_pair_values_A_to_be_greater_than_B_with_context`** with `or_equal`: both cells
  highlighted.
- **The web app's switch to bronze (Next steps 6) left out**: not part of "until silver", and it changes when the
  webapps server starts (it reads bronze's columns through `get_bronze_columns` as it starts, and stops when it cannot).
- **The test files kept** in `user_files_dev/grosens_readings/`, and the test loads in dev's bronze and `ctl_loads`:
  `reset_database` empties dev's warehouse if wanted. Silver on dev holds the test day 2026-12-09 (`test_02`), which a
  real Submit of today replaces.

#### Resolved with the user

- **A value that is not a number is null without a word when its pair is null too.** `cast_select` makes it null, so
  `.` in both `ec_min` and `ec_max` reads as nothing typed and passes. Confirmed on dev with `test_07_lone_dot.csv`
  (`.` in both EC values of 1.30 left, in both WC of 1.30 right): `published`, the four values null in silver, `.` in
  bronze, only the 40 overwrite warnings. The user's choice: acceptable in staging, but the web app refuses a lone
  separator (`read_typed_value` asks for at least one digit). Only a lone `.` could get there from the app: `2.` and
  `.5` are numbers.

#### What the guide could say

- Step 7: no `: ` in a yml description (or quote it); `accepted_range`'s `inclusive` is for both ends.
- Step 7: a pair of values both or neither is a conditional `not_null` on each, so the failure names the cell.
- Step 10: the staging models do not pass sqlfluff's layout rules as they stand: lint for new findings only.
- Step 11: a script that writes the test files from one good file (one bad value per rule), and a loop that runs each
  load and waits for it, kept in the repo once tests are allowed: here both lived in the scratchpad.

### 2026-12-09: Submit in Chrome, then sneaky input

By Claude in Chrome, on dev, through the page only (the user's rule: no file written by hand).

1. **A good Submit**, before any reset: 1.30 left and 1.29 left typed (`45,5` became `45.5`). `published`, 40 replaced;
   the file reached `user_files_dev/grosens_readings/2026-12-09.csv` through the `webapps` container (its bind, unchecked
   until then), its rows in `fct_grosens_readings`.
2. **`reset_database`**, then sneaky input on the empty warehouse:

| Typed | What happened |
|---|---|
| `1e5`, `-1`, ` 5`, `1.2.3`, `<b>5</b>` | refused at the keystroke, the cell put back |
| a room or room side cell | not editable |
| Submit clicked twice | the second refused: "Not submitted: a submission is loading" |
| `٤٥` (Arabic-Indic digits) as `wc_min`, `60` as `wc_max` | let through by the web app; `refused`, the cell red, "wc_min is missing or not a number, while wc_max is there" |
| `３` and `４` (fullwidth digits) as the EC pair | let through by the web app; **`published` with both null**, no warning: the values lost without a word |
| `0.001`, `0.004` | `published`, above 0 in staging, **`0.00` in gold** |
| `00045`, `98.9999` | `published`, `45` and `98.9999` in silver, `45.00` and `99.00` in gold |

Found:
- **Digits other than 0 to 9 pass the web app**: `read_typed_value`'s `\d` is Unicode in Python, so any script's
  digits match. Staging cannot cast them: null, so a pair of them passes as nothing typed, the lone-dot hole again.
- **Gold can show what staging refused**: a value from above 0 to below 0.005 is `0.00` in gold, and one from 98.995
  is `99.00`, while staging says above 0 and below 99.
- **The daily sheet is empty without journal entries**: its spine starts at the first journal entry, so after the
  reset the day's GroSens readings were in `fct_grosens_readings` but not in `fct_journal_entries__daily`. On a
  warehouse with journal entries, a GroSens day before the first one would not show either.

Fixed the same day, the user's choices:
- the web app takes digits 0 to 9 only: `[0-9]` for `\d` in `_TYPED_VALUE`. Checked by calling `read_typed_value`
  (`３` and `٤٥` refused); **not yet seen in the page**: after a restart of the `webapps` container the page still
  took `５` and `٦`, so the container seems not to run the repo's code (to check on Windows)
- staging: every EC and WC value from 0.01 to 99, both ends included, one `accepted_range` each (inclusive, its
  default). Checked in Chrome: `0.001` and `0.004` refused, "ec_min must be from 0.01 to 99"; `99` passed
- the daily sheet's spine starts at the first day of any dataset it shows and ends at the Sunday of the later of today
  and their last day: `dbt_utils.union_relations` of `local_date` from `fct_journal_entries` and
  `fct_grosens_readings`. Checked on dev with no journal entries: rows from 2026-12-09, the GroSens values in them

## Decisions

- 2026-12-09:
  - the name `grosens_readings`, the dataset's and the web app's; EC in mS/cm, WC in %
  - written by the web app on the day itself, at any time; no batches
  - one grain, room side, from the csv to `fct_grosens_readings`; pivoted only in `fct_journal_entries__daily`
  - business key room, room side, local date; `left` is benches 1 to 3, `right` benches 5 to 7
  - one file per day, every flowering room side in it (40 rows), submitted again whole; the newest replaces
  - an empty row kept in silver, so it replaces; dropped in gold
  - EC and WC each a min and max pair, both or neither; values above 0, min at most max, WC below 100
    (100 ruled out the same day: the sensor never returns it)
  - 2 decimals in gold, EC `numeric(4,2)`, WC `numeric(5,2)`
  - later the same day: EC and WC both below 99, so both are `numeric(4,2)` in gold
  - later again: EC and WC from 0.01 to 99, so gold never shows `0.00`; the web app takes digits 0 to 9 only; the
    daily sheet starts at the first day of any dataset it shows
  - the csv header and bronze's columns `date_time, room, room_side, ec_min, ec_max, wc_min, wc_max`, all `TEXT`;
    `min` and `max`, Excel adapts
  - the web app: one page, a grid of the day's draft, one line per room side, Submit
  - a `,` typed becomes `.`, silently
  - rejected: one csv row per room, split into sides in staging (two silver rows would share one `row_id`); room and
    local date as silver's key (the uniqueness and overwrite tests expect one row per key); a draft per submission
    and empty rooms left out by the web app (an empty side would not replace its earlier row)
  - by Claude, confirmed by the user the same day, unchanged: the staging messages; both or neither as a conditional
    `not_null` on each value; min at most max as the pair test with `or_equal`; the switch to bronze after silver;
    the test files and loads kept on dev (see the implementation log, the warehouse up to silver)
