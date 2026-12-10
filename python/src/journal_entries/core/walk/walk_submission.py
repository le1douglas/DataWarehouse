"""The submission of a walk's csv, then the load of the submission: everything the review page's Submit does, nothing
of how it is shown.

- the csv copied to the dataset's folder of the user files, named by today and the walk, <yyyy-mm-dd>-<walk>.csv
- temporary: the same csv in the old format too, in OLD_SUBMIT_DIR under the same name
- only once both are written, the submission is loaded: the shared Submission's (_shared/core/warehouse/submission.py)
- published: the csv is removed, for the walk's next pass. anything else: it stays, to be fixed and submitted again
- one load per walk at a time, found again by a page opened while it runs (get_running_submission)
"""

from datetime import datetime

from _shared.core.warehouse import submission
from _shared.core.warehouse.submission import Submission
from _shared.settings import TIMEZONE
from journal_entries.core.journal_entry.journal_entry_csv import JournalEntryCsv
from journal_entries.core.journal_entry.to_old_journal_entries import write_old_journal_entries
from journal_entries.core.walk.walk import Walk
from journal_entries.settings import OLD_SUBMIT_DIR, WALKS, get_always_allow_review


def is_submit_allowed(walk_name: str, journal: JournalEntryCsv) -> bool:
    """Whether the walk's csv may be submitted, and so reviewed: only once the walk is complete, but always with
    always allow review set.

    - not read with always allow review set: Walk parses the values, and a test csv holds ones it cannot, such as
      ml 3.5
    """
    return get_always_allow_review() or Walk(WALKS[walk_name], journal).is_complete()


class WalkSubmission(Submission):
    """One submission of the walk's csv, today's: its two files, then its load. Made for each submission, so today is
    the day it is made.

    - is_overwriting: only the csv in the dataset's folder, the one in the old format is temporary, overwritten
      without asking
    """

    def __init__(self, walk_name: str, journal: JournalEntryCsv) -> None:
        file_name = f"{datetime.now(TIMEZONE):%Y-%m-%d}-{walk_name}.csv"
        super().__init__(_get_key(walk_name), JournalEntryCsv.DATASET, file_name, on_published=journal.delete)
        self._walk_name = walk_name
        self._journal = journal
        self.old_target = OLD_SUBMIT_DIR / file_name

    def write(self) -> None:
        """Writes both files, overwriting any there.

        - OSError: a file could not be written
        - ValueError: a row the old format cannot place, as its room, bench or spot is not of the walk
        """
        rows = self._journal.read_rows()
        self.copy(self._journal.path)
        write_old_journal_entries(rows, WALKS[self._walk_name], self.old_target)


def get_running_submission(walk_name: str) -> Submission | None:
    """The walk's submission whose load runs, or None when none runs: for a page opened while it runs, such as after
    a refresh or in another tab, to wait for it too (wait_for_load)."""
    return submission.get_running_submission(_get_key(walk_name))


def _get_key(walk_name: str) -> str:
    """The walk's key among the submissions of every web app: one load per walk at a time."""
    return f"{JournalEntryCsv.DATASET}/{walk_name}"
