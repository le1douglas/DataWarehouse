"""The submission of a day's draft of GroSens readings, then its load: everything the page's Submit does, nothing of
how it is shown.

- made once the draft is ready (prepare_for_submit), named by the moment it returns
- the draft copied as it is to the dataset's folder of the user files, <yyyy-mm-dd>.csv, overwriting the day's
  file: no question, the grid shows what it replaces
- then loaded: the shared Submission's (_shared/core/warehouse/submission.py)
- published or not: the draft stays as it is, the grid shows the whole day
- one load of the draft at a time, found again by a page opened while it runs (the shared get_running_submission)
"""

from datetime import datetime

from _shared.core.warehouse.submission import Submission
from grosens_readings.core.grosens_readings_csv import GrosensReadingsCsv


class GrosensReadingsSubmission(Submission):
    """One submission of the day's draft, made ready at submitted_at: its file, then its load."""

    def __init__(self, draft: GrosensReadingsCsv, submitted_at: datetime) -> None:
        super().__init__(draft, f"{submitted_at:%Y-%m-%d}.csv")
        self._draft = draft

    def write(self) -> None:
        """Copies the draft to the file, overwriting one there.

        - OSError: the file could not be written
        """
        self.copy(self._draft.path)
