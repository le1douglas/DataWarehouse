"""The submission of a day's draft of GroSens readings, then its load: everything the page's Submit does, nothing of
how it is shown.

- every row still in_progress skipped in the draft, date_time now: the draft is then ready
- the draft copied as it is to the dataset's folder of the user files, <yyyy-mm-dd>.csv, overwriting the day's
  file: no question, the grid shows what it replaces
- then loaded: the shared Submission's (_shared/core/warehouse/submission.py)
- published or not: the draft stays as it is, the grid shows the whole day
- one load for the app at a time, found again by a page opened while it runs (get_running_submission)
"""

from datetime import datetime

from _shared.core.warehouse import submission
from _shared.core.warehouse.submission import Submission
from _shared.settings import TIMEZONE
from grosens_readings.core.grosens_readings_csv import GrosensReadingsCsv


class GrosensReadingsSubmission(Submission):
    """One submission of the day's draft: its file, then its load."""

    def __init__(self, draft: GrosensReadingsCsv) -> None:
        dataset = GrosensReadingsCsv.DATASET
        super().__init__(dataset, dataset, f"{draft.day:%Y-%m-%d}.csv")
        self._draft = draft

    def write(self) -> None:
        """Skips the rows still in_progress, date_time now, then copies the draft to the file, overwriting one there.

        - ValueError: the draft is not today's, such as a page left open past midnight: the rows it skips would be on
          another day than its file's. or its header not recognized
        - OSError: the file could not be written
        """
        now = datetime.now(TIMEZONE)
        if now.date() != self._draft.day:
            raise ValueError(f"the draft is of {self._draft.day:%Y-%m-%d}, not of today: open the page again")
        self._draft.skip_in_progress(now)
        self.copy(self._draft.path)


def get_running_submission() -> Submission | None:
    """The app's submission whose load runs, or None when none runs: for a page opened while it runs, such as after a
    refresh or in another tab, to wait for it too (wait_for_load)."""
    return submission.get_running_submission(GrosensReadingsCsv.DATASET)
