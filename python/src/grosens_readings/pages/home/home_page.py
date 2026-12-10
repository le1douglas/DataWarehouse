"""The page at /grosens_readings: today's draft of GroSens readings as a grid, its submission, and the load of the
submission."""

from datetime import datetime

from nicegui import background_tasks, ui

from _shared.core.warehouse.submission import Submission, get_running_submission
from _shared.settings import TIMEZONE
from _shared.ui.load_dialog import LoadDialog
from _shared.ui.load_report_box import LoadReportBox
from _shared.ui.status_bar import StatusBar
from grosens_readings.core.grosens_readings_csv import GrosensReadingsCsv
from grosens_readings.core.grosens_readings_submission import GrosensReadingsSubmission
from grosens_readings.pages.home.ui.readings_grid import ReadingsGrid


@ui.page("/grosens_readings")
def draw_home_page() -> None:
    """Today's draft as a grid, each value edited in place: an earlier day's is never shown. Back to the home page,
    and Submit: then the load of the submission, in the load dialog. Published, the dialog says so and the grid stays
    as it is; otherwise why above the grid and on its cells.

    What a submission writes and loads is the GrosensReadingsSubmission's (core/grosens_readings_submission.py): the
    page asks, waits and shows. The load is the server's, not the page's: a page opened while it runs shows the load
    dialog until it ends, then how it ended, as the page that submitted it."""
    today = datetime.now(TIMEZONE).date()
    draft = GrosensReadingsCsv()
    # a draft of an earlier day removed: a new day starts empty
    draft.start_over_if_earlier(today)

    async def submit() -> None:
        """Makes the draft ready, writes the day's submission, overwriting one there, then loads it.

        - a load running, started in another tab: nothing written, the file it reads stays as it is
        """
        if get_running_submission(draft) is not None:
            ui.notify("Not submitted: a submission is loading, open the page again", type="warning")
            return
        try:
            submission = GrosensReadingsSubmission(draft, draft.prepare_for_submit())
            submission.write()
        except (OSError, ValueError) as error:
            ui.notify(f"Not submitted: {error}", type="negative")
            return
        submission.start_load()
        await show_load(submission)

    async def show_load(submission: Submission) -> None:
        """The load dialog open until the submission's load ends, then what it ended with.

        - published: the dialog stays open with the rows replaced, its Done closes it. the highlights of an earlier
          load gone, the grid as it is
        - anything else: the dialog closed, the load's state and its failures of the file in the report box, its
          failures of the rows in the grid, to be fixed and submitted again
        - no report: the box says why, the grid stays as it is
        - the page closed while it waited, such as before a refresh: nothing drawn, the page opened since shows it
        """
        load_dialog.show(submission)
        try:
            outcome = await submission.wait_for_load()
        except BaseException:
            # its elements are deleted with the page: changing one warns, as the page is gone
            if not load_dialog.is_deleted:
                load_dialog.close()
            raise
        if load_dialog.is_deleted:
            return
        if outcome.is_published:
            load_dialog.show_published(outcome.replaced_rows)
            report_box.set_visibility(False)
            grid.show_failures([])
            return
        load_dialog.close()
        if not outcome.is_reported:
            report_box.show_problem(outcome.headline)
            return
        report_box.show_failures(outcome.headline, outcome.failures_load)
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
        ui.button("Submit", icon="send", on_click=submit).props("flat")
    # one for the page: open while a submission loads, and after it when published
    load_dialog = LoadDialog(on_done=lambda: load_dialog.close())
    # why the load of the submission was not published: hidden until one is not
    report_box = LoadReportBox()
    grid = ReadingsGrid(draft).classes("w-full grow")
    # opened while a submission loads, such as after a refresh or in another tab: waits for it too
    running_submission = get_running_submission(draft)
    if running_submission is not None:
        background_tasks.create(show_load(running_submission), name="show the running load", context=ui.context.client)
