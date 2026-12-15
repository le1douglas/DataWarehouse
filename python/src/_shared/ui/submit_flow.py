"""What Submit starts, the same for every web app: the question, the draft made ready, its file written, its load
started, then the load shown in every open page of the draft. And how a page hears the loads of its draft
(hear_loads), which the flow and each page use.

What it asks of the draft, the submission and its events is core (_shared/core/warehouse/submission.py,
load_events.py): here how it is shown.
"""

from collections.abc import Callable
from datetime import datetime

from nicegui import ui

from _shared.core.warehouse.load_events import LoadListener, add_page_listener, remove_page_listener
from _shared.core.warehouse.load_outcome import LoadOutcome
from _shared.core.warehouse.submission import Submission, get_running_submission
from _shared.core.work_in_progress_csv import WorkInProgressCsv
from _shared.settings import TIMEZONE
from _shared.ui.confirm_dialog import ConfirmDialog
from _shared.ui.load_dialog import LoadDialog
from _shared.ui.load_report_box import LoadReportBox

# one set of texts for every dataset: they name no part of one, such as a walk
_REPLACE_QUESTION = "Today's submission is there already. Replace its readings with these?"


def hear_loads(draft: WorkInProgressCsv, listener: LoadListener) -> None:
    """The page being drawn hears the draft's loads while it is open, to show them: each event in its own client's
    context, so drawn in this page whichever tab started the load.

    - no longer heard once the page is closed, its client deleted: a refresh or a tab closed, not a reconnect
    - called as the page is drawn, in its context
    """
    client = ui.context.client

    def in_page[**P](callback: Callable[P, None]) -> Callable[P, None]:
        def call(*args: P.args, **kwargs: P.kwargs) -> None:
            with client:
                callback(*args, **kwargs)

        return call

    page_listener = LoadListener(
        on_load_started=in_page(listener.on_load_started),
        on_load_published=in_page(listener.on_load_published),
        on_load_not_published=in_page(listener.on_load_not_published),
    )
    add_page_listener(draft, page_listener)
    client.on_delete(lambda: remove_page_listener(draft, page_listener))


class SubmitFlow:
    """The draft's Submit and its loads, in the page that makes it: its question, its load dialog, and its report box,
    drawn where the flow is made, above the page's grid.

    - Submit: the page's own button, wherever it likes, calls submit. whether it is allowed is the page's
    - every load of the draft followed, whichever tab started it: one running as the flow is made at once, then each
      started after, until the page closes. a Submit while one runs follows that one
    - published: the load dialog stays open with the rows replaced, the report box hidden. Done closes it, then calls
      the page's on_user_done, such as back to the home page
    - not published: the dialog closed, the load's state and its failures of the file in the report box; no report,
      the box says why
    - knows no grid: the page highlights its rows from the events it hears itself (hear_loads)
    """

    def __init__(self, draft: WorkInProgressCsv, on_user_done: Callable[[], None] = lambda: None) -> None:
        self._draft = draft
        self._on_user_done = on_user_done
        # one dialog each for the page: the question, and the load
        self._confirm_dialog = ConfirmDialog()
        self._load_dialog = LoadDialog(on_done=self._finish)
        # why the load was not published: hidden until one is not
        self._report_box = LoadReportBox()
        hear_loads(
            draft,
            LoadListener(
                on_load_started=self._show_load,
                on_load_published=self._show_published,
                on_load_not_published=self._show_not_published,
            ),
        )
        # opened while a load of the draft runs, such as after a refresh or in another tab: followed at once
        running_submission = get_running_submission(draft)
        if running_submission is not None:
            self._show_load(running_submission)

    async def submit(self) -> None:
        """Submits the draft, in one order for every dataset:

        1. the moment taken, the submission made from it: its file named
        2. the file of the day there: the question first. Cancel, nothing written
        3. at once, nothing awaited, so no other tab gets in between: a load of the draft running, nothing done, that
           load followed already. otherwise the draft made ready with the moment, the file written, the load started
        4. the load shown in every open page of the draft, this one too: from its events

        - an OSError or ValueError: not submitted, its message
        """
        moment = datetime.now(TIMEZONE)
        submission = Submission(self._draft, moment)
        if submission.is_overwriting() and not await self._confirm_dialog.ask(_REPLACE_QUESTION, "Replace", "save"):
            return
        # a load started while the question was asked: its dialog is open already, the user sees it end
        if get_running_submission(self._draft) is not None:
            return
        try:
            self._draft.prepare_for_submit(moment)
            submission.write()
        except (OSError, ValueError) as error:
            ui.notify(f"Not submitted: {error}", type="negative")
            return
        submission.start_load()

    def _show_load(self, submission: Submission) -> None:
        """The load dialog, open until the load ends."""
        self._load_dialog.show(submission)

    def _show_published(self, submission: Submission, outcome: LoadOutcome) -> None:
        """The dialog stays open with the rows replaced and Done, the report of an earlier load hidden.

        - shown again first: a page that missed the start, such as one drawn as the load ended
        """
        self._load_dialog.show(submission)
        self._load_dialog.show_published(outcome.replaced_rows)
        self._report_box.set_visibility(False)

    def _show_not_published(self, _: Submission, outcome: LoadOutcome) -> None:
        """The dialog closed, why in the report box: the load's state and its failures of the file, or why there is
        no report."""
        self._load_dialog.close()
        if outcome.is_reported:
            self._report_box.show_failures(outcome.headline, outcome.failures_load)
        else:
            self._report_box.show_problem(outcome.headline)

    def _finish(self) -> None:
        """Done, after a published load: the dialog closed, then the page's on_user_done."""
        self._load_dialog.close()
        self._on_user_done()
