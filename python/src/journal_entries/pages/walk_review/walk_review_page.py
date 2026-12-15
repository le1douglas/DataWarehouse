"""The review page of a walk, /journal_entries/<walk>/review: its csv as a grid, its submission, and the load of
the submission."""

from nicegui import background_tasks, ui

from _shared.core.warehouse.submission import Submission, get_running_submission
from _shared.ui.confirm_dialog import ConfirmDialog
from _shared.ui.load_dialog import LoadDialog
from _shared.ui.load_report_box import LoadReportBox
from _shared.ui.status_bar import StatusBar
from _shared.ui.work_in_progress_grid import WorkInProgressGrid
from journal_entries.core.journal_entry.journal_entry_csv import JournalEntryCsv
from journal_entries.core.walk.walk import is_review_allowed
from journal_entries.core.walk.walk_submission import WalkSubmission
from journal_entries.settings import WALKS


@ui.page("/journal_entries/{name}/review")
def draw_walk_review_page(name: str) -> None:
    """The csv of the walk of the name as a grid, each value edited in place. Back to the walk page, where
    the pen is connected again, and Submit: then the load of the submission, in the load dialog. Published, it ends
    there; otherwise why above the grid. Another name goes back to the home page, a walk not complete to its page (but
    with always allow review set, settings dialog).

    What a submission writes and loads is the WalkSubmission's (core/walk/walk_submission.py): the page asks, waits and
    shows. The load is the server's, not the page's: a page opened while it runs shows the load dialog until it ends,
    then how it ended, as the page that submitted it."""
    if name not in WALKS:
        ui.navigate.to("/journal_entries")
        return
    journal = JournalEntryCsv(name)
    # reviewed only when submitted: a walk not complete goes back to its page, but with always allow review set
    if not is_review_allowed(journal):
        ui.navigate.to(f"/journal_entries/{name}")
        return

    async def submit() -> None:
        """Makes the csv ready, writes today's submission of the walk, then loads it. Asks first when today's
        submission is there: Cancel keeps it, Replace overwrites it, and its load replaces the day's readings in the
        warehouse too.

        - made ready before the question, as its moment names the file: Cancel leaves n.a in the empty values, shown
          as they are on the walk page

        - one question for both: the user sees one submission of the day, not a file and a warehouse
        - a load of the walk running, started in another tab: nothing written, the file it reads stays as it is
        """
        try:
            submission = WalkSubmission(journal, journal.prepare_for_submit())
        except (OSError, ValueError) as error:
            ui.notify(f"Not submitted: {error}", type="negative")
            return
        if submission.is_overwriting() and not await confirm_dialog.ask(
            f"The {name} walk was already submitted today. Replace its readings with these?", "Replace", "save"
        ):
            return
        # after the question, as a load may start while it is asked: nothing awaited from here to start_load
        if get_running_submission(journal) is not None:
            ui.notify(f"Not submitted: a submission of the {name} walk is loading, open the page again", type="warning")
            return
        try:
            submission.write()
        except (OSError, ValueError) as error:
            ui.notify(f"Not submitted: {error}", type="negative")
            return
        submission.start_load()
        await show_load(submission)

    async def show_load(submission: Submission) -> None:
        """The load dialog open until the submission's load ends, then what it ended with.

        - published: the dialog stays open, its Done back to the home page. the Submission has removed the csv, so
          the page has nothing left to show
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
            return
        load_dialog.close()
        if not outcome.is_reported:
            report_box.show_problem(outcome.headline)
            return
        report_box.show_failures(outcome.headline, outcome.failures_load)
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
        submit_button = ui.button("Submit", icon="send", on_click=submit).props("flat")
        # asked once: the grid adds, deletes and moves no row, so the walk stays as complete as it was
        submit_button.set_enabled(is_review_allowed(journal))
    # one dialog for the page: a submission that would overwrite one
    confirm_dialog = ConfirmDialog()
    # one for the page: open while a submission loads, and after it when published
    load_dialog = LoadDialog(on_done=lambda: ui.navigate.to("/journal_entries"))
    # why the load of the submission was not published: hidden until one is not
    report_box = LoadReportBox()
    grid = WorkInProgressGrid(journal).classes("w-full grow")
    # opened while a submission of the walk loads, such as after a refresh or in another tab: waits for it too
    running_submission = get_running_submission(journal)
    if running_submission is not None:
        background_tasks.create(show_load(running_submission), name="show the running load", context=ui.context.client)
