"""The review page of a walk, /walk/<walk>/review: its csv as a grid, its export, and the load of the export."""

from nicegui import ui

from webapps.core.journal_entry.journal_entry_csv import JournalEntryCsv
from webapps.core.walk.export import Export, is_export_allowed
from webapps.pages.walk_review.ui.load_dialog import LoadDialog
from webapps.pages.walk_review.ui.load_report_box import LoadReportBox
from webapps.pages.walk_review.ui.review_grid import ReviewGrid
from webapps.settings import WALKS, get_work_in_progress_csv_path
from webapps.ui.confirm_dialog import ConfirmDialog
from webapps.ui.status_bar import StatusBar


@ui.page("/walk/{name}/review")
def draw_walk_review_page(name: str) -> None:
    """The csv of the walk of the name as a grid, each value edited in place. Back to the walk page, where
    the pen is connected again, and Export: then the load of the export, its report above the grid. Another name goes
    back to the home page, a walk not complete to its page (but with always allow review set, settings dialog).

    What an export writes and loads is the Export's (core/walk/export.py): the page asks, waits and shows."""
    if name not in WALKS:
        ui.navigate.to("/")
        return
    journal = JournalEntryCsv(get_work_in_progress_csv_path(name))
    # reviewed only when exported: a walk not complete goes back to its page, but with always allow review set
    if not is_export_allowed(name, journal):
        ui.navigate.to(f"/walk/{name}")
        return

    async def export() -> None:
        """Writes today's export of the walk, then loads it. Asks first when today's export is there: Cancel keeps
        it."""
        walk_export = Export(name, journal)
        existing = [str(path) for path in walk_export.get_existing_targets()]
        if existing and not await confirm_dialog.ask(f"Overwrite {', '.join(existing)}?", "Overwrite", "save"):
            return
        try:
            walk_export.write()
        except (OSError, ValueError) as error:
            ui.notify(f"Not exported: {error}", type="negative")
            return
        ui.notify(f"File exported: {walk_export.target.name}", type="positive")
        await load(walk_export)

    async def load(walk_export: Export) -> None:
        """Loads the export, the load dialog open until it ends, and shows what it ended with: its state and its
        failures of the file in the report box, its failures of the rows in the grid.

        - published: the Export has emptied the csv, so the grid is emptied too, and Export asked again
        - anything else: the grid stays, its failures highlighted, to be fixed and exported again
        - no report: the box says why, the grid stays as it is
        """
        load_dialog.show(walk_export.target.name)
        try:
            outcome = await walk_export.load()
        finally:
            load_dialog.close()
        if not outcome.is_reported:
            report_box.show_problem(outcome.headline)
            return
        report_box.show_report(outcome.is_published, outcome.headline, outcome.failures_load)
        if outcome.is_published:
            grid.empty()
            export_button.set_enabled(is_export_allowed(name, journal))
        else:
            grid.show_failures(outcome.failures_rows)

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
        # asked once: the grid adds, deletes and moves no row, so the walk stays as complete as it was
        export_button.set_enabled(is_export_allowed(name, journal))
    # one dialog for the page: an export that would overwrite one
    confirm_dialog = ConfirmDialog()
    # one for the page: open while an export loads
    load_dialog = LoadDialog()
    # what the load of the export ended with: hidden until an export
    report_box = LoadReportBox()
    grid = ReviewGrid(journal).classes("w-full grow")
