"""The page at /grosens_readings: today's draft of GroSens readings as a grid, its submission, and the load of the
submission."""

from datetime import datetime

from nicegui import ui

from _shared.core.warehouse.load_outcome import LoadOutcome
from _shared.settings import TIMEZONE
from _shared.ui.status_bar import StatusBar
from _shared.ui.submit_flow import SubmitFlow
from grosens_readings.core.grosens_readings_csv import GrosensReadingsCsv
from grosens_readings.pages.home.ui.readings_grid import ReadingsGrid


@ui.page("/grosens_readings")
def draw_home_page() -> None:
    """Today's draft as a grid, each value edited in place: an earlier day's is never shown. Back to the home page,
    and Submit: then the load of the submission, in the load dialog. Published, the dialog says so and the grid stays
    as it is; otherwise why above the grid and on its cells.

    What Submit does and how a load is shown is the shared SubmitFlow's (_shared/ui/submit_flow.py), which reads the
    load from Airflow, also as the page opens. The page places the button and highlights its grid."""
    today = datetime.now(TIMEZONE).date()
    # today's: made again from today's copy after a Submit, new the next day
    draft = GrosensReadingsCsv(today)

    def show_row_failures(outcome: LoadOutcome) -> None:
        """A load's end on the grid's cells: published, none; not published, its failures of the rows. No report: the
        grid as it was."""
        if outcome.is_published:
            grid.show_failures([])
        elif outcome.is_reported:
            grid.show_failures(outcome.failures_rows)

    ui.page_title("GroSens readings")
    # the screen's height, so the grid fills what the bar leaves
    ui.query(".nicegui-content").classes("h-screen")
    status_bar = StatusBar()
    with status_bar.left:
        ui.button("Back", icon="arrow_back", on_click=lambda: ui.navigate.to("/")).props("flat")
    with status_bar.center:
        ui.label("GroSens readings").classes("text-xl font-bold")
        ui.label(f"{today:%A %d %B %Y}").classes("text-lg text-gray-500")
    with status_bar.right:
        ui.button("Submit", icon="send", on_click=lambda: submit_flow.submit()).props("flat")
    # its report box here, above the grid. Done of a published load only closes its dialog
    # - its load read once the page is connected, so after the grid is drawn: it highlights the grid
    submit_flow = SubmitFlow(draft, on_load_ended=show_row_failures)
    grid = ReadingsGrid(draft).classes("w-full grow")
