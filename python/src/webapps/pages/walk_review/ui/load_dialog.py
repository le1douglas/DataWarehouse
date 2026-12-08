"""The load dialog of the review page: over the page while Airflow loads a walk's submission, each step of the load as
it goes, and, when the load is published, its end."""

from collections.abc import Callable

from nicegui import ui

from webapps.core.walk.submission import Submission
from webapps.core.warehouse.load_step import LoadStep

# seconds between two reads of the submission's steps: Airflow is looked at less often (load_dataset.POLL_INTERVAL),
# so a change shows soon after it is read
_READ_INTERVAL = 0.5
# each status of a step, but running: its icon and its color. a running step has a spinner
_STATUS_ICONS = {
    "pending": ("radio_button_unchecked", "grey"),
    "done": ("check_circle", "positive"),
    "failed": ("cancel", "negative"),
    "skipped": ("remove_circle_outline", "grey"),
}


class LoadDialog(ui.dialog):
    """The file being loaded and the steps of its load, open from the load's start, opened by the page.

    - persistent: Escape and a click outside do not close it, so nothing is edited or submitted while the load runs
    - one for the page, opened again with another submission each time
    - the steps read from the submission while open, drawn again only when they changed
    - a spinner alone until the first steps, a moment after the load starts
    - a load not published: closed by the page, which shows why
    - a published one: stays open with the load's state in words and Done (on_done), as the walk's csv is emptied
    """

    def __init__(self, on_done: Callable[[], None]) -> None:
        super().__init__()
        self.props("persistent")
        self._submission: Submission | None = None
        self._steps: tuple[LoadStep, ...] = ()
        with self, ui.card():
            self._message = ui.label().classes("text-lg")
            self._draw_steps()
            self._wait_note = ui.label("this may take up to a minute").classes("text-grey")
            with ui.column().classes("w-full") as self._published_box:
                self._headline = ui.label()
                with ui.row().classes("w-full justify-end"):
                    ui.button("Done", icon="done", on_click=on_done).props("autofocus")
        self._timer = ui.timer(_READ_INTERVAL, self._read_steps, active=False)
        self.on_value_change(lambda event: self._timer.activate() if event.value else self._timer.deactivate())

    def show(self, submission: Submission) -> None:
        """Opens with the submission's file and the steps of its load so far."""
        self._submission = submission
        self._message.set_text(f"Submitting {submission.target.name}")
        self._wait_note.set_visibility(True)
        self._published_box.set_visibility(False)
        self._read_steps()
        self.open()

    def show_published(self, headline: str) -> None:
        """The load's end, when published: its last steps, its state in words and Done."""
        self._read_steps()
        self._message.set_text(f"Submitted {self._submission.target.name}")
        self._wait_note.set_visibility(False)
        self._headline.set_text(headline)
        self._published_box.set_visibility(True)

    def _read_steps(self) -> None:
        if self._submission is None or self._submission.steps == self._steps:
            return
        self._steps = self._submission.steps
        self._draw_steps.refresh()

    @ui.refreshable_method
    def _draw_steps(self) -> None:
        if not self._steps:
            ui.spinner(size="lg")
            return
        for step in self._steps:
            with ui.row().classes("items-center no-wrap"):
                if step.status == "running":
                    ui.spinner(size="1.5em")
                else:
                    icon, color = _STATUS_ICONS[step.status]
                    ui.icon(icon, color=color, size="1.5em")
                ui.label(step.description).classes("text-grey" if step.status in ("pending", "skipped") else "")
