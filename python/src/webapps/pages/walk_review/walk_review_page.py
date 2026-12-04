"""The review page of a walk, /walk/<walk>/review: its csv as a grid, its export, and the load of the export."""

from datetime import datetime
from pathlib import Path

import httpx
from nicegui import ui

from webapps.pages.walk_review.ui.load_dialog import LoadDialog
from webapps.pages.walk_review.ui.load_report_box import LoadReportBox
from webapps.pages.walk_review.ui.review_grid import ReviewGrid
from webapps.settings import EXPORT_DIR, OLD_EXPORT_DIR, TIMEZONE, WALKS, get_work_in_progress_csv_path
from webapps.state.journal_entry.journal_entry_csv import JournalEntryCsv
from webapps.state.journal_entry.to_old_journal_entries import write_old_journal_entries
from webapps.state.walk.walk import Walk
from webapps.state.warehouse import load_dataset
from webapps.state.warehouse.failures_feedback_load import read_failures_feedback_load
from webapps.state.warehouse.failures_feedback_row import read_failures_feedback_rows
from webapps.ui.confirm_dialog import ConfirmDialog
from webapps.ui.status_bar import StatusBar

# the dataset of load_dataset a walk's export is
DATASET = "journal_entries"
# temporary, while the load report is tried out: Export always on, complete walk or not, and after a published load
EXPORT_ALWAYS = True


@ui.page("/walk/{name}/review")
def draw_walk_review_page(name: str) -> None:
    """The csv of the walk of the name as a grid, each value edited in place. Back to the walk page, where
    the pen is connected again, and Export, only once the walk is complete: then the load of the export, its report
    above the grid. Another name goes back to the home page."""
    if name not in WALKS:
        ui.navigate.to("/")
        return
    journal = JournalEntryCsv(get_work_in_progress_csv_path(name))
    # read once: the grid adds, deletes and moves no row, so the walk stays as complete as it was
    # - not read with EXPORT_ALWAYS: Walk parses the values, and a test csv holds ones it cannot, such as ml 3.5
    is_complete = EXPORT_ALWAYS or Walk(WALKS[name], journal).is_complete()

    async def export() -> None:
        """Copies the csv to EXPORT_DIR, named by today and the walk, <yyyy-mm-dd>-<walk>.csv. Asks first when
        today's export of the walk is there: Cancel keeps it.

        - temporary: the same csv in the old format too, in OLD_EXPORT_DIR under the same name: asks first when
          either is there
        - only once both are written, the export is loaded (load)
        """
        file_name = f"{datetime.now(TIMEZONE):%Y-%m-%d}-{name}.csv"
        target = EXPORT_DIR / file_name
        old_target = OLD_EXPORT_DIR / file_name
        existing = [str(path) for path in (target, old_target) if path.exists()]
        if existing and not await confirm_dialog.ask(f"Overwrite {', '.join(existing)}?", "Overwrite", "save"):
            return
        try:
            journal.export(target)
            write_old_journal_entries(journal.read_rows(), WALKS[name], old_target)
        # ValueError: a row the old format cannot place, as its room, bench or spot is not of the walk
        except (OSError, ValueError) as error:
            ui.notify(f"Not exported: {error}", type="negative")
            return
        ui.notify(f"File exported: {target.name}", type="positive")
        await load(target)

    async def load(target: Path) -> None:
        """Loads the file exported, a run of load_dataset, the load dialog open until it ends, and shows what it
        ended with: its state and its failures of the file in the report box, its failures of the rows in the grid.

        - published: the csv is emptied for the walk's next pass, and so is the grid. Export goes off: the walk is
          no longer complete
        - anything else: the csv and the grid stay, to be fixed and exported again
        - no report: the box says why, the grid stays as it is
        """
        load_dialog.show(target.name)
        try:
            report = await load_dataset.load_file(DATASET, target)
        except (httpx.HTTPError, TimeoutError) as error:
            report_box.show_problem(f"Not loaded: {error}")
            return
        finally:
            load_dialog.close()
        if report is None:
            report_box.show_problem("The load ended with no report: Airflow's log of report_failures says why")
            return
        published = load_dataset.is_published(report)
        # null when dbt broke before any test
        headline = report["state_description"] or f"The load ended {report['state']}: Airflow's log says why"
        report_box.show_report(published, headline, read_failures_feedback_load(report))
        if published:
            journal.empty()
            grid.empty()
            export_button.set_enabled(EXPORT_ALWAYS)
        else:
            grid.show_failures(read_failures_feedback_rows(report))

    ui.page_title(f"{name.capitalize()} walk: review")
    # the screen's height, so the grid fills what the bar leaves
    ui.query(".nicegui-content").classes("h-screen")
    status_bar = StatusBar()
    with status_bar.left:
        ui.button("Back", icon="arrow_back", on_click=lambda: ui.navigate.to(f"/walk/{name}")).props("flat")
    with status_bar.center:
        ui.label(f"{name.capitalize()} walk: review").classes("text-xl font-bold")
    with status_bar.right:
        export_button = ui.button("Export", icon="file_download", on_click=export).props("flat")
        export_button.set_enabled(is_complete)
    # one dialog for the page: an export that would overwrite one
    confirm_dialog = ConfirmDialog()
    # one for the page: open while an export loads
    load_dialog = LoadDialog()
    # what the load of the export ended with: hidden until an export
    report_box = LoadReportBox()
    grid = ReviewGrid(journal).classes("w-full grow")
