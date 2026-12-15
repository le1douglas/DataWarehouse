"""The review page of a walk, /journal_entries/<walk>/review: its csv as a grid, its submission, and the load of
the submission."""

from datetime import datetime

from nicegui import ui

from _shared.core.warehouse.load_outcome import LoadOutcome
from _shared.settings import TIMEZONE
from _shared.ui.status_bar import StatusBar
from _shared.ui.submit_flow import SubmitFlow
from _shared.ui.work_in_progress_grid import WorkInProgressGrid
from journal_entries.core.journal_entry.journal_entry_csv import JournalEntryCsv
from journal_entries.core.journal_entry.to_old_journal_entries import write_old_format
from journal_entries.core.walk.walk import is_review_allowed
from journal_entries.settings import WALKS


@ui.page("/journal_entries/{name}/review")
def draw_walk_review_page(name: str) -> None:
    """The csv of the walk of the name as a grid, each value edited in place. Back to the walk page, where
    the pen is connected again, and Submit: then the load of the submission, in the load dialog. Published, its Done
    goes back to the home page; otherwise why above the grid and on its cells. Another name goes back to the home
    page, a walk not complete to its page (but with always allow review set, settings dialog).

    What Submit does and how a load is shown is the shared SubmitFlow's (_shared/ui/submit_flow.py), which reads the
    load from Airflow, also as the page opens. The page places the button, allows it, highlights its grid, and writes
    the old format of the submitted file (temporary, core/journal_entry/to_old_journal_entries.py)."""
    if name not in WALKS:
        ui.navigate.to("/journal_entries")
        return
    # today's: made again from today's copy after a Submit, new the next day, so not reviewed
    draft = JournalEntryCsv(name, datetime.now(TIMEZONE).date())
    # reviewed only when submitted: a walk not complete goes back to its page, but with always allow review set
    if not is_review_allowed(draft):
        ui.navigate.to(f"/journal_entries/{name}")
        return

    def show_row_failures(outcome: LoadOutcome) -> None:
        """A load's end on the grid's cells: published, none; not published, its failures of the rows. No report: the
        grid as it was."""
        if outcome.is_published:
            grid.show_failures([])
        elif outcome.is_reported:
            grid.show_failures(outcome.failures_rows)

    ui.page_title(f"{name.capitalize()} walk: review")
    # the screen's height, so the grid fills what the bar leaves
    ui.query(".nicegui-content").classes("h-screen")
    status_bar = StatusBar()
    with status_bar.left:
        ui.button("Back", icon="arrow_back", on_click=lambda: ui.navigate.to(f"/journal_entries/{name}")).props("flat")
    with status_bar.center:
        ui.label(f"{name.capitalize()} walk: review").classes("text-xl font-bold")
    with status_bar.right:
        submit_button = ui.button("Submit", icon="send", on_click=lambda: submit_flow.submit()).props("flat")
        # asked once: the grid adds, deletes and moves no row, so the walk stays as complete as it was
        submit_button.set_enabled(is_review_allowed(draft))
    # its report box here, above the grid. Done of a published load: back to the home page, the walk done
    # - its load read once the page is connected, so after the grid is drawn: it highlights the grid
    submit_flow = SubmitFlow(
        draft,
        on_user_done=lambda: ui.navigate.to("/journal_entries"),
        on_file_written=write_old_format,
        on_load_ended=show_row_failures,
    )
    grid = WorkInProgressGrid(draft).classes("w-full grow")
