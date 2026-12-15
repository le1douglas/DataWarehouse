"""The submission of a walk's csv, then the load of the submission: everything the review page's Submit does, nothing
of how it is shown.

- made once the csv is ready (prepare_for_submit), named by the moment it returns
- the csv copied to the dataset's folder of the user files, named by that day and the walk, <yyyy-mm-dd>-<walk>.csv
- temporary: the same csv in the old format too, in OLD_SUBMIT_DIR under the same name
- only once both are written, the submission is loaded: the shared Submission's (_shared/core/warehouse/submission.py)
- published: the csv is removed, for the walk's next pass. anything else: it stays, to be fixed and submitted again
- one load per walk at a time, found again by a page opened while it runs (the shared get_running_submission)
"""

from dataclasses import asdict
from datetime import datetime

from _shared.core.warehouse.submission import Submission
from journal_entries.core.journal_entry.journal_entry_csv import JournalEntryCsv
from journal_entries.core.journal_entry.to_old_journal_entries import write_old_journal_entries
from journal_entries.settings import OLD_SUBMIT_DIR, WALKS


class WalkSubmission(Submission):
    """One submission of the walk's csv, made ready at submitted_at: its two files, then its load.

    - is_overwriting: only the csv in the dataset's folder, the one in the old format is temporary, overwritten
      without asking
    """

    def __init__(self, journal: JournalEntryCsv, submitted_at: datetime) -> None:
        file_name = f"{submitted_at:%Y-%m-%d}-{journal.name}.csv"
        super().__init__(journal, file_name, on_published=journal.delete)
        self._journal = journal
        self.old_target = OLD_SUBMIT_DIR / file_name

    def write(self) -> None:
        """Writes both files, overwriting any there.

        - OSError: a file could not be written
        - ValueError: a row the old format cannot place, as its room, bench or spot is not of the walk
        """
        rows = [asdict(row) for row in self._journal.read_rows()]
        self.copy(self._journal.path)
        write_old_journal_entries(rows, WALKS[self._journal.name], self.old_target)
