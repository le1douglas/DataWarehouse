# GroSens readings

Status: spec agreed 2026-12-09 (steps 1 and 2 of `docs/ADDING_A_DATASET.md` done, bronze's columns agreed). Nothing of
the dataset built yet: the next session starts at [Next steps](#next-steps). The dataset is `grosens_readings`, and so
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
  `wc_max` both or neither. Every value above 0, min at most max, WC at most 100 (a sensor in pure water: unlikely,
  possible). EC has no upper bound of its own.
- Any number of decimals typed. Silver keeps what the file sends (CLAUDE.md, Data rules), gold rounds to 2: EC
  `numeric(4,2)`, WC `numeric(5,2)` (100 does not fit `numeric(4,2)`).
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
- every value above 0, WC at most 100
- `ec_min <= ec_max`, `wc_min <= wc_max`

Together, 40 rows, the unique key and the room test mean every room side once.

## The output

- `fct_grosens_readings`, a fact of its own (Kimball) at the atomic grain: one row per room side and local date with
  at least one value. Primary key `local_date, room, room_side`, `row_id` unique, foreign key `room` to `dim_rooms`.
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
  decimal separator, `,` or `.`: a `,` becomes `.` without a word (the separator staging reads; a Dutch keyboard's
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

- `grosens_readings/core/`: the day's csv (as `journal_entry_csv.py`, `DATASET = "grosens_readings"`), the submission
  (as `walk/submission.py`). No UI, so tested without a browser.
- `grosens_readings/pages/home/`: the page and its grid.
- The load dialog, the report box and the failure tooltip are in `journal_entries/pages/walk_review/ui/`: moved to
  `_shared/ui/` to be shared, a change of journal entries' code of its own.

## Where it stands (2026-12-09)

Done, on branch `feature-1-2-0`, with this spec:
- the web app shell renamed from `python/src/grosens/` to `python/src/grosens_readings/` (folder, url, imports,
  docstrings) and in `docs/CODING_STANDARDS.md` (Web apps): still the empty page
- `docs/GLOSSARY.md`: the section GroSens readings (GroSens, GroSens reading, Room side, Water content)

Nothing else of the dataset or its web app is built.

## Next steps

One at a time, a report after each, the user's OK before any change that is not a doc (CLAUDE.md, How to work). The
order agreed 2026-12-09, the web app first.

1. The page and its grid (web app design above), with `DATASETS` still empty: it needs no warehouse. Before it, ask
   about moving the load dialog, report box and failure tooltip to `_shared/ui/` (a change of journal entries' code).
2. Bronze (guide step 4): `dw_bronze.brnz_grosens_readings` in `postgres/01_create_schemas_and_tables.sql`, `TEXT`
   columns `date_time, room, room_side, ec_min, ec_max, wc_min, wc_max` (agreed), the source in `sources.yml`, applied to
   dev's database.
3. User files folder (step 5): `user_files_dev/grosens_readings/.gitkeep` and prod's, the comments that list the
   folders, the bind in the `webapps` service (`docker/compose.yaml`).
4. Staging (step 7): `stg_grosens_readings`, `assign_local_date`, the data tests above, each message's wording asked.
5. Silver (step 8): `slvr_grosens_readings`, `unique_key: [local_date, room, room_side]`.
6. The web app's csv side: the day's draft, Submit, the load (`DATASETS = ("grosens_readings",)`).
7. Gold (step 9): `fct_grosens_readings`, then the GroSens columns of `fct_journal_entries__daily` renamed and typed;
   the user changes the Excel sheet.
8. Build and test loads on dev (steps 10 and 11), docs (step 13), and corrections to `docs/ADDING_A_DATASET.md` where
   it turned out wrong.

The guide's step 3 asks for a branch `feature-<name>` from `dev`: the user chose to keep working on `feature-1-2-0`
(2026-12-09).

## Decisions

- 2026-12-09:
  - the name `grosens_readings`, the dataset's and the web app's; EC in mS/cm, WC in %
  - written by the web app on the day itself, at any time; no batches
  - one grain, room side, from the csv to `fct_grosens_readings`; pivoted only in `fct_journal_entries__daily`
  - business key room, room side, local date; `left` is benches 1 to 3, `right` benches 5 to 7
  - one file per day, every flowering room side in it (40 rows), submitted again whole; the newest replaces
  - an empty row kept in silver, so it replaces; dropped in gold
  - EC and WC each a min and max pair, both or neither; values above 0, min at most max, WC at most 100
  - 2 decimals in gold, EC `numeric(4,2)`, WC `numeric(5,2)`
  - the csv header and bronze's columns `date_time, room, room_side, ec_min, ec_max, wc_min, wc_max`, all `TEXT`;
    `min` and `max`, Excel adapts
  - the web app: one page, a grid of the day's draft, one line per room side, Submit
  - a `,` typed becomes `.`, silently
  - rejected: one csv row per room, split into sides in staging (two silver rows would share one `row_id`); room and
    local date as silver's key (the uniqueness and overwrite tests expect one row per key); a draft per submission
    and empty rooms left out by the web app (an empty side would not replace its earlier row)
