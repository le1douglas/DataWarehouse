"""The load report box of the review page: above the grid, what the load of the submission ended with."""

from nicegui import ui

from webapps.core.warehouse.failures_feedback_load import FailuresFeedbackLoad

# each status of a failure of the file: its icon and its color
_STATUS_ICONS = {
    "error": ("report", "negative"),
    "fail": ("error", "negative"),
    "warn": ("warning", "warning"),
    "skipped": ("skip_next", "grey"),
}


class LoadReportBox(ui.card):
    """A headline, the load's state in words, and below it each failure of the file as a whole.

    - hidden until the page's first load, then each load shows its own
    - the failures of the rows are the grid's: highlighted there, not listed here
    """

    def __init__(self) -> None:
        super().__init__()
        self.classes("w-full")
        self._failures: list[FailuresFeedbackLoad] = []
        with self:
            with ui.row().classes("items-center"):
                self._icon = ui.icon("", size="md")
                self._headline = ui.label().classes("text-lg")
            self._draw_failures()
        self.set_visibility(False)

    def show_report(self, published: bool, headline: str, failures: list[FailuresFeedbackLoad]) -> None:
        """A load's report: published or not, its state in words, and its failures of the file."""
        self._show("check_circle" if published else "cancel", "positive" if published else "negative", headline)
        self._failures = failures
        self._draw_failures.refresh()

    def show_problem(self, text: str) -> None:
        """A load with no report: Airflow could not be reached, or the run ended without one."""
        self._show("cloud_off", "negative", text)
        self._failures = []
        self._draw_failures.refresh()

    def _show(self, icon: str, color: str, headline: str) -> None:
        self._icon.set_name(icon)
        self._icon.set_text_color(color)
        self._headline.set_text(headline)
        self.set_visibility(True)

    @ui.refreshable_method
    def _draw_failures(self) -> None:
        for failure in self._failures:
            icon, color = _STATUS_ICONS[failure.status]
            with ui.row().classes("items-center"):
                ui.icon(icon, color=color)
                ui.label(failure.description)
