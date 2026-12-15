"""The csv of a walk's journal entries: one row per absolute position of the walk, from the start, what the walk page
reads and writes, the review grid edits, and Submit copies as it is.

What the dataset fills its rows with is here: the walk's absolute positions. A row is a JournalEntry
(journal_entry.py), written as it is. The file's format and mechanics are the shared WorkInProgressCsv's.
"""

from _shared.core.work_in_progress_csv import WorkInProgressCsv
from journal_entries.core.journal_entry.journal_entry import AbsolutePosition, JournalEntry
from journal_entries.settings import WALKS


class JournalEntryCsv(WorkInProgressCsv[JournalEntry]):
    """The csv of the walk of the name in WALKS, journal_entries/<walk>.csv: one row per absolute position of the
    walk, in walk order.

    - one csv per walk: removed once the review page has submitted it, the next read makes it again, every row
      in_progress, its values empty: a walk starts empty
    - a row in_progress holds its key only, unless the review or a Submit that failed set a value in it: what is
      typed in its card is the page's, until it is confirmed or skipped
    - the walk page writes one row at a time, by its key (write_row, reset_row). the review page sets values in place
    """

    # its bronze table is brnz_journal_entries, and its submission a load of it (walk_submission.py)
    DATASET = "journal_entries"
    ROW = JournalEntry

    def __init__(self, walk_name: str) -> None:
        super().__init__(walk_name)
        self._walk = WALKS[walk_name]

    def get_keys(self) -> list[AbsolutePosition]:
        """Every absolute position of the walk, in walk order: rooms in their order, in each every spot of a bench,
        then the next bench."""
        walk = self._walk
        return [(room, bench, spot) for room in walk.rooms for bench in walk.benches for spot in walk.spots]
