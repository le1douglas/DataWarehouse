"""The load dialog of the review page: over the page while Airflow loads a walk's submission."""

from nicegui import ui


class LoadDialog(ui.dialog):
    """A spinner and the file being loaded, open from the load's start to its end, opened and closed by the page.

    - persistent: Escape and a click outside do not close it, so nothing is edited or submitted while the load runs
    - one for the page, opened again with another file each time
    """

    def __init__(self) -> None:
        super().__init__()
        self.props("persistent")
        with self, ui.card().classes("items-center"):
            ui.spinner(size="lg")
            self._message = ui.label()
            ui.label("this may take up to a minute")

    def show(self, file_name: str) -> None:
        """Opens with the file's name."""
        self._message.set_text(f"Submitting {file_name}")
        self.open()
