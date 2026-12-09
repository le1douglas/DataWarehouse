"""The submission of a day's draft of GroSens readings, then its load: everything the page's Submit does, nothing of
how it is shown.

- every row of the draft copied to SUBMIT_DIR, <yyyy-mm-dd>.csv, date_time stamped now, overwriting the day's file:
  no question, the grid shows what it replaces
- then loaded: the shared Submission's (_shared/core/warehouse/submission.py)
- published or not: the draft stays as it is, the grid shows the whole day
- one load for the app at a time, found again by a page opened while it runs (get_running_submission)
"""

from datetime import datetime

from _shared.core.warehouse import submission
from _shared.core.warehouse.submission import Submission
from _shared.settings import TIMEZONE
from grosens_readings.core.grosens_readings_csv import DATASET, GrosensReadingsCsv
from grosens_readings.settings import SUBMIT_DIR


class GrosensReadingsSubmission(Submission):
    """One submission of the day's draft: its file, then its load."""

    def __init__(self, draft: GrosensReadingsCsv) -> None:
        super().__init__(DATASET, DATASET, SUBMIT_DIR / f"{draft.day:%Y-%m-%d}.csv")
        self._draft = draft

    def write(self) -> None:
        """Writes the file, date_time now, overwriting one there.

        - ValueError: the draft is not today's, such as a page left open past midnight: date_time would put its
          readings on another day than its file's. or its header not recognized
        - OSError: the file could not be written
        """
        now = datetime.now(TIMEZONE)
        if now.date() != self._draft.day:
            raise ValueError(f"the draft is of {self._draft.day:%Y-%m-%d}, not of today: open the page again")
        self._draft.write_submission(self.target, now)


def get_running_submission() -> Submission | None:
    """The app's submission whose load runs, or None when none runs: for a page opened while it runs, such as after a
    refresh or in another tab, to wait for it too (wait_for_load)."""
    return submission.get_running_submission(DATASET)
