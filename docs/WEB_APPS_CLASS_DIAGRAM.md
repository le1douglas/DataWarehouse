# Web apps: class diagram

The classes and modules of the web apps in `python/src`, as of 2026-12-15 (after the simplification of 05), in four diagrams: the shared core, the
shared UI, and each web app. Each box sits in the folder it is saved in. The rules behind the layout are in
`docs/CODING_STANDARDS.md` (Web apps).

How to read them:
- a box is a class, or a module of functions marked `<<module>>` (Python modules without a class, such as
  `load_dataset.py`)
- a folder is a Mermaid namespace, its name the folder's path with `_` for `/`: `shared_core_warehouse` is
  `python/src/_shared/core/warehouse/`. The tables under each diagram give the exact path
- `<|--` inherits, `..|>` implements a protocol, `*--` owns (made and kept by), `-->` uses, `..>` makes or returns
- members are the public ones; a module's constants only where they decide behaviour

## 1. Shared core: the draft and the warehouse

No NiceGUI here (ruff's `TID251`). The draft is a csv of rows; the warehouse is reached only through Airflow's REST
API, one client for every DAG.

```mermaid
classDiagram
    direction LR

    namespace shared {
        class settings {
            <<module>>
            TIMEZONE
            VERSION
            USER_FILES_MOUNT
            WORK_IN_PROGRESS_MOUNT
            AIRFLOW_API_URL
            get_submitted_files_folder(dataset) Path
            get_submitted_file_name(draft_name, day) str
        }
        class PersistentSetting~T~ {
            key: str
            default: T
            get() T
            set(value)
        }
    }

    namespace shared_core {
        class clock {
            <<module>>
            now() datetime
            today() date
        }
        class WebApp {
            <<dataclass>>
            title: str
            home_url: str
        }
        class web_apps {
            <<module>>
            WEB_APPS_URL
            get_web_app_names() list
            load_web_apps() tuple~WebApp~
        }
        class WorkInProgressRow {
            <<abstract>>
            KEY_COLUMNS
            reading_status: str
            date_time: str
            initial(key) Self$
            get_value_columns() tuple$
            mark(status, timestamp)
            get_key() tuple
            is_in_progress() bool
            has_value() bool
        }
        class WorkInProgressCsv~Row~ {
            <<abstract>>
            DATASET
            ROW
            name: str
            path: Path
            get_columns() tuple$
            get_keys() list*
            get_submitted_file_path(day) Path
            read_rows() list~Row~
            read_row(key) Row
            write_row(row)
            reset_row(key)
            is_complete() bool
            prepare_for_submit(moment)
            delete()
        }
    }

    namespace shared_core_warehouse {
        class AirflowDag {
            dag_id: str
            start_run(conf) str
            get_run(run_id) DagRun
            find_latest_run(conf_contains) DagRun
            get_task_states(run_id) dict
            read_xcom(run_id, task_id) Any
            run_to_end(conf, task_id, timeout) Any
            wait_for_end(run_id, timeout) DagRun
        }
        class DagRun {
            <<dataclass>>
            run_id: str
            state: str
            has_ended() bool
        }
        class rooms {
            <<module>>
            DAG get_reference_data
            REFERENCE ref_rooms
            get_room_names(assigned_stage, room_time) list~str~
        }
        class load_dataset {
            <<module>>
            DAG load_dataset
            start_run(dataset, path) str
            find_latest_run(path) DagRun
            get_run(run_id) DagRun
            read_steps(run) tuple~LoadStep~
            read_report(run_id) dict
            is_published(report) bool
        }
        class LoadStep {
            <<dataclass>>
            description: str
            status: LoadStepStatus
        }
        class Submission {
            dataset: str
            target: Path
            file_name: str
            write()
            is_overwriting() bool
            start_load() str
        }
        class submission {
            <<module>>
            find_todays_run(draft, today) DagRun
            is_loading(draft, today) bool
        }
        class LoadOutcome {
            <<dataclass>>
            headline: str
            is_reported: bool
            is_published: bool
            replaced_rows: int
            failures_load: list
            failures_rows: list
            from_report(report) LoadOutcome$
            unreported(headline) LoadOutcome$
        }
        class FailuresFeedbackLoad {
            <<dataclass>>
            status: str
            description: str
        }
        class FailuresFeedbackRow {
            <<dataclass>>
            load_record_number: int
            status: str
            description: str
            fields: dict
            is_whole_row() bool
            get_cells() tuple
        }
        class FailuresFeedbackLineage {
            <<dataclass>>
            value: Any
            sent: dict
        }
        class FailuresFeedbackCell {
            <<dataclass>>
            load_record_number: int
            column: str
            status: str
            failures: list
        }
    }

    web_apps ..> WebApp : loads each web_app.py's
    WorkInProgressCsv ..> WorkInProgressRow : its columns are ROW's fields
    WorkInProgressCsv --> settings : its folders

    AirflowDag ..> DagRun
    rooms --> AirflowDag : first call per process
    load_dataset --> AirflowDag
    load_dataset ..> LoadStep
    Submission --> WorkInProgressCsv : copies the working file of
    Submission --> load_dataset : starts its load
    submission --> load_dataset
    LoadOutcome --> load_dataset : reads the report
    LoadOutcome *-- FailuresFeedbackLoad
    LoadOutcome *-- FailuresFeedbackRow
    FailuresFeedbackRow *-- FailuresFeedbackLineage : fields, by staging column
    FailuresFeedbackCell o-- FailuresFeedbackRow
```

| Namespace | Folder |
|---|---|
| `shared` | `python/src/_shared/` |
| `shared_core` | `python/src/_shared/core/` |
| `shared_core_warehouse` | `python/src/_shared/core/warehouse/` |

`submission` is the module `submission.py`, `Submission` its class; `failures_feedback_cell.py` also has the functions
that place each failure on its cells (`read_failures_feedback_cells`, `read_whole_row_statuses`).

## 2. Shared UI: the pages' building blocks

NiceGUI elements, each a subclass of the NiceGUI element it is, not drawn: `ConfirmDialog` and `LoadDialog` of
`ui.dialog`, `LoadReportBox` of `ui.card`, `StatusBar` of `ui.grid`, `WorkInProgressGrid` of `ui.aggrid`,
`FailureTooltip` of `ui.element`. `draw_submit_page` puts them together: a web app's
submit page is one call to it.

```mermaid
classDiagram
    direction TB

    namespace shared_ui {
        class submit_page {
            <<module>>
            draw_submit_page(draft, title, back_url, subtitle, read_cell_input, is_submit_allowed, on_user_done, on_file_written)
        }
        class StatusBar {
            left: row
            center: row
            right: row
            StatusBar(title, subtitle, back_url)
        }
        class status_bar {
            <<module>>
            draw_back_button(url) button
            draw_version_label() label
        }
        class page_layout {
            <<module>>
            fill_screen_height()
        }
        class SubmitFlow {
            SubmitFlow(draft, on_user_done, on_file_written, on_load_ended)
            submit()
        }
        class ConfirmDialog {
            ask(question, answer, icon) bool
        }
        class LoadDialog {
            show(file_name, steps)
            show_steps(steps)
            show_published(replaced_rows)
        }
        class LoadReportBox {
            show_failures(headline, failures)
            show_problem(text)
        }
        class WorkInProgressGrid {
            WorkInProgressGrid(draft, read_cell_input)
            show_outcome(outcome)
            show_failures(failures)
        }
        class CellInput {
            <<type>>
            str to str or None
        }
        class FailureTooltip {
            <<vue>>
            grid_handlers() dict
            add_failures(key, failures)
            clear_contents()
        }
        class failure_status_classes {
            <<module>>
            CELL_CLASSES
            ROW_CLASSES
            TEXT_CLASSES
        }
    }

    namespace shared_pages_home {
        class shared_home_page {
            <<module>>
            draw_home_page()
            route /
        }
    }

    submit_page ..> StatusBar
    submit_page ..> SubmitFlow
    submit_page ..> WorkInProgressGrid
    submit_page --> page_layout
    StatusBar --> status_bar : Back
    SubmitFlow *-- ConfirmDialog
    SubmitFlow *-- LoadDialog
    SubmitFlow *-- LoadReportBox
    SubmitFlow ..> WorkInProgressGrid : on_load_ended, its outcome
    WorkInProgressGrid *-- FailureTooltip
    WorkInProgressGrid --> CellInput
    WorkInProgressGrid --> failure_status_classes
    LoadDialog --> failure_status_classes
    FailureTooltip --> failure_status_classes
    shared_home_page --> StatusBar
```

| Namespace | Folder |
|---|---|
| `shared_ui` | `python/src/_shared/ui/` (`FailureTooltip` with `failure_tooltip.vue`) |
| `shared_pages_home` | `python/src/_shared/pages/home/` (`home_page.py`) |

What each uses from the shared core (diagram 1): `SubmitFlow` makes a `Submission`, reads `submission.find_todays_run`,
`load_dataset.get_run` and `read_steps`, and `read_run_outcome`; `WorkInProgressGrid` reads and writes the
`WorkInProgressCsv` and places a `LoadOutcome`'s failures with `failures_feedback_cell`; the home page reads
`web_apps.load_web_apps()`.

## 3. GroSens readings

The smallest web app, and the shape of a new one: a row class, a csv class, its settings and routes, and a page that
is the shared submit page.

```mermaid
classDiagram
    direction LR

    namespace shared_core {
        class WorkInProgressRow {
            <<abstract>>
        }
        class WorkInProgressCsv~Row~ {
            <<abstract>>
        }
        class WebApp {
            <<dataclass>>
        }
    }
    namespace shared_core_warehouse {
        class rooms {
            <<module>>
            get_room_names(assigned_stage) list~str~
        }
    }
    namespace shared_ui {
        class submit_page {
            <<module>>
            draw_submit_page(...)
        }
    }

    namespace grosens_readings {
        class grosens_web_app {
            <<module>>
            WEB_APP: WebApp
        }
        class grosens_routes {
            <<module>>
            HOME
        }
        class grosens_settings {
            <<module>>
            TITLE
            ROOM_STAGE flowering
        }
    }
    namespace grosens_readings_core {
        class GrosensReading {
            <<dataclass>>
            KEY_COLUMNS room room_side
            room: str
            room_side: str
            ec_min: str
            ec_max: str
            wc_min: str
            wc_max: str
        }
        class GrosensReadingsCsv {
            DATASET grosens_readings
            ROW GrosensReading
            GrosensReadingsCsv(today)
            get_keys() list~RoomSide~
        }
        class decimal_input {
            <<module>>
            read_decimal_input(text) str
        }
    }
    namespace grosens_readings_pages_home {
        class grosens_home_page {
            <<module>>
            draw_home_page()
            route /grosens_readings
        }
    }

    WorkInProgressRow <|-- GrosensReading
    WorkInProgressCsv <|-- GrosensReadingsCsv : Row = GrosensReading
    GrosensReadingsCsv --> rooms : flowering rooms, walk order
    GrosensReadingsCsv --> grosens_settings
    grosens_web_app ..> WebApp
    grosens_web_app --> grosens_routes
    grosens_web_app --> grosens_home_page : imports, registers its route
    grosens_home_page --> submit_page
    grosens_home_page ..> GrosensReadingsCsv : today's draft
    grosens_home_page --> decimal_input : read_cell_input
```

| Namespace | Folder |
|---|---|
| `grosens_readings` | `python/src/grosens_readings/` (`web_app.py`, `routes.py`, `settings.py`) |
| `grosens_readings_core` | `python/src/grosens_readings/core/` |
| `grosens_readings_pages_home` | `python/src/grosens_readings/pages/home/` |

## 4. Journal entries

The drip and drain walks: the same draft and submit page as GroSens, plus the walk page, where the pen measures and
the walk decides.

```mermaid
classDiagram
    direction LR

    namespace shared_core {
        class WorkInProgressRow {
            <<abstract>>
        }
        class WorkInProgressCsv~Row~ {
            <<abstract>>
        }
    }
    namespace shared_core_warehouse {
        class rooms {
            <<module>>
            get_room_names(assigned_stage, room_time) list~str~
        }
        class Submission
    }
    namespace shared_ui {
        class submit_page {
            <<module>>
            draw_submit_page(...)
        }
        class StatusBar
        class ConfirmDialog
    }

    namespace journal_entries {
        class journal_web_app {
            <<module>>
            WEB_APP: WebApp
        }
        class journal_routes {
            <<module>>
            HOME
            WALK
            WALK_REVIEW
            get_walk_url(name) str
            get_walk_review_url(name) str
        }
        class journal_settings {
            <<module>>
            TITLE
            WALKS: dict of WalkSettings
            USE_MOCK_PEN: PersistentSetting
            ALWAYS_ALLOW_REVIEW: PersistentSetting
            OLD_SUBMIT_DIR
        }
        class WalkSettings {
            <<dataclass>>
            assigned_stage: str
            room_time: str
            benches: tuple
            spots: tuple
        }
    }

    namespace journal_entries_core_journal_entry {
        class JournalEntry {
            <<dataclass>>
            KEY_COLUMNS room bench spot
            device room bench spot: str
            ml ec ph temperature remarks: str
            is_ready() bool
            has_reading() bool
            with_live_values(live_values) JournalEntry
            make_confirmed(device, timestamp) JournalEntry
            make_skipped(timestamp) JournalEntry
        }
        class JournalEntryCsv {
            DATASET journal_entries
            ROW JournalEntry
            JournalEntryCsv(walk_name, today)
            get_keys() list~AbsolutePosition~
        }
        class to_old_journal_entries {
            <<module>>
            write_old_format(submission)
        }
    }

    namespace journal_entries_core_walk {
        class Walk {
            draft: JournalEntryCsv
            live_values: dict
            open_room: str
            selected: AbsolutePosition
            get_rooms() list
            get_entries(room) list~JournalEntry~
            select(position)
            move(direction) bool
            move_room(step) bool
            confirm(device)
            skip()
            delete(position)
            receive_live_value(metric, value)
            is_confirm_allowed() bool
            is_complete() bool
        }
        class walk {
            <<module>>
            get_walk_title(name) str
            is_review_allowed(draft, always_allow_review) bool
        }
    }

    namespace journal_entries_core_pens {
        class Pen {
            <<protocol>>
            connected: bool
            connecting: bool
            name: str
        }
        class OnePen {
            receive_connected(name)
            receive_notification(uuid, data)
        }
        class MockPen {
            connect()
            send_live_values()
        }
    }

    namespace journal_entries_pages_walk {
        class WalkPage {
            WalkPage(name, walk)
            is_confirm_allowed() bool
            write(entry)
            press(key)
            select(position)
            confirm()
            skip()
            ask_delete(position)
        }
        class walk_page {
            <<module>>
            ARROW_DIRECTIONS
            ROOM_STEPS
            draw_walk_page(name)
            route /journal_entries/name
        }
    }

    namespace journal_entries_pages_walk_ui {
        class JournalEntryCard {
            JournalEntryCard(entry, is_selected, live_values, actions)
            scroll_into_view()
        }
        class CardActions {
            <<protocol>>
            is_confirm_allowed() bool
            write(entry)
            press(key)
            select(position)
            confirm()
            skip()
            ask_delete(position)
        }
        class RoomPanels
        class RoomSelector
        class ConnectDialog
        class WalkCompleteDialog
        class pen_link {
            <<module>>
            link_pen(use_mock_pen, on_live, on_error) Pen
        }
    }

    namespace journal_entries_pages_walk_review {
        class walk_review_page {
            <<module>>
            draw_walk_review_page(name)
            route /journal_entries/name/review
        }
    }

    namespace journal_entries_pages_home {
        class journal_home_page {
            <<module>>
            draw_home_page()
            route /journal_entries
        }
        class SettingsDialog
    }

    WorkInProgressRow <|-- JournalEntry
    WorkInProgressCsv <|-- JournalEntryCsv : Row = JournalEntry
    JournalEntryCsv --> journal_settings : its walk
    JournalEntryCsv --> rooms : the walk's rooms, walk order
    journal_settings *-- WalkSettings
    to_old_journal_entries --> Submission

    Walk *-- JournalEntryCsv
    Walk ..> JournalEntry : reads, confirms, skips
    Pen <|.. OnePen
    Pen <|.. MockPen

    journal_web_app --> journal_routes
    journal_web_app --> journal_home_page : imports
    journal_web_app --> walk_page : imports
    journal_web_app --> walk_review_page : imports

    walk_page ..> WalkPage
    WalkPage *-- Walk
    WalkPage --> pen_link : its pen
    pen_link ..> OnePen
    pen_link ..> MockPen
    WalkPage *-- ConnectDialog
    WalkPage *-- RoomSelector
    WalkPage *-- RoomPanels
    RoomPanels *-- JournalEntryCard : the open room's cards
    CardActions <|.. WalkPage
    JournalEntryCard --> CardActions : actions
    WalkPage *-- WalkCompleteDialog
    WalkPage *-- ConfirmDialog
    WalkPage *-- StatusBar
    WalkPage --> journal_settings : USE_MOCK_PEN, ALWAYS_ALLOW_REVIEW
    WalkPage --> walk : is_review_allowed

    walk_review_page --> submit_page
    walk_review_page --> to_old_journal_entries : on_file_written
    walk_review_page --> journal_settings : ALWAYS_ALLOW_REVIEW
    journal_home_page *-- SettingsDialog
    SettingsDialog --> journal_settings : sets USE_MOCK_PEN, ALWAYS_ALLOW_REVIEW
```

| Namespace | Folder |
|---|---|
| `journal_entries` | `python/src/journal_entries/` (`web_app.py`, `routes.py`, `settings.py`) |
| `journal_entries_core_journal_entry` | `python/src/journal_entries/core/journal_entry/` (`to_old_journal_entries.py` temporary) |
| `journal_entries_core_walk` | `python/src/journal_entries/core/walk/` |
| `journal_entries_core_pens` | `python/src/journal_entries/core/pens/` |
| `journal_entries_pages_home` | `python/src/journal_entries/pages/home/` (`SettingsDialog` in `ui/`) |
| `journal_entries_pages_walk` | `python/src/journal_entries/pages/walk/` |
| `journal_entries_pages_walk_ui` | `python/src/journal_entries/pages/walk/ui/` (`pen_link.py` with `one_pen.js`) |
| `journal_entries_pages_walk_review` | `python/src/journal_entries/pages/walk_review/` |

## Outside the web apps

What the web apps read from Airflow, each through `AirflowDag` (diagram 1). Nothing is read as the server starts, and
a draft's columns come from its row class, not from Airflow:

| DAG | Read by | When |
|---|---|---|
| `get_reference_data` | `rooms` (`ref_rooms`) | the first time a page needs the rooms, once per server process |
| `load_dataset` | `load_dataset`, `submission`, `LoadOutcome` | at Submit, and as a submit page opens |
