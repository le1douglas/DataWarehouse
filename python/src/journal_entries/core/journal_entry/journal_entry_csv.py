"""The csv of a walk's journal entries: one row per absolute position of the walk, from the start, what the walk page
reads and writes, the review grid edits, and Submit copies as it is.

What the dataset fills its rows with is here: n.a, the date_time with its offset, the reading_status. What a journal
entry holds is journal_entry.py: the csv writes it as it is. Its ml and live values are text already, the decimals of
the pen's included: only None is n.a, so a row read and written again is unchanged. The file's format and mechanics
are the shared WorkInProgressCsv's.
"""

from datetime import datetime

from _shared.core.work_in_progress_csv import IN_PROGRESS, WorkInProgressCsv
from _shared.settings import TIMEZONE
from journal_entries.core.journal_entry.journal_entry import METRICS, AbsolutePosition, JournalEntry
from journal_entries.settings import WALKS

# a value not taken: None in a journal entry. never an empty string, so staging tells it from a value lost on the way
NOT_AVAILABLE = "n.a"


class JournalEntryCsv(WorkInProgressCsv):
    """The csv of the walk of the name in WALKS, journal_entries/<walk>.csv: one row per absolute position of the
    walk, in walk order.

    - one csv per walk: removed once the review page has submitted it, the next read makes it again, every row
      in_progress, its values empty: a walk starts empty
    - a row in_progress holds its key only: what is typed in its card is the page's, until it is confirmed or skipped
    - the walk page writes one row at a time, by its key. the review page sets values in place (update_value)
    """

    # its bronze table is brnz_journal_entries, and its submission a load of it (walk_submission.py)
    DATASET = "journal_entries"
    # the columns a review may set: every other stays as the app wrote it
    EDITABLE_COLUMNS = ("ml", "ec", "ph", "temperature", "remarks")
    # the absolute position: which journal entry of the walk it is
    KEY_COLUMNS = ("room", "bench", "spot")

    def __init__(self, walk_name: str) -> None:
        super().__init__(walk_name)
        self._walk = WALKS[walk_name]

    def get_keys(self) -> list[AbsolutePosition]:
        """Every absolute position of the walk, in walk order: rooms in their order, in each every spot of a bench,
        then the next bench."""
        walk = self._walk
        return [(room, bench, spot) for room in walk.rooms for bench in walk.benches for spot in walk.spots]

    def read_entries(self) -> dict[AbsolutePosition, JournalEntry]:
        """Every journal entry of the csv, by absolute position, in the csv's order: the walk's.

        - assumed, not checked: each absolute position is of the walk, and once only
        """
        entries = (_parse_row(row) for row in self.read_rows())
        return {entry.get_absolute_position(): entry for entry in entries}

    def write_entry(self, entry: JournalEntry) -> None:
        """Writes the entry to its row, found by its absolute position, by writing the csv again. The other rows as
        they were.

        - confirmed or skipped: every value of it. in_progress: its key only, every other value empty
        """
        position = entry.get_absolute_position()
        rows = self.read_rows()
        written = _format_row(entry) if entry.is_confirmed() else self._make_initial_row(position)
        self._find_row(rows, position).update(written)
        self._write_rows(rows)

    def read_text(self) -> str:
        """The csv as it is on disk, made when missing."""
        self.read_rows()
        return self.path.read_text()


def format_value(value: str | None) -> str:
    """The ml or a live value as the csv writes it: as it is, n.a for none."""
    return NOT_AVAILABLE if value is None else value


def _format_row(entry: JournalEntry) -> dict[str, str]:
    """The row of a confirmed entry, every value as text: None is n.a."""
    row = {
        # ISO 8601 with its offset, such as +01:00: TIMEZONE's when it was stamped, summer time included
        "date_time": entry.date_time.isoformat(timespec="microseconds"),
        "device": entry.device,
        "spot": entry.spot,
        "ml": format_value(entry.ml),
        "room": entry.room,
        "bench": entry.bench,
        # only spaces is none
        "remarks": entry.remarks.strip(),
        "reading_status": entry.reading_status,
    }
    for metric in METRICS:
        row[metric] = format_value(getattr(entry, metric))
    return {column: row[column] for column in JournalEntryCsv.get_columns()}


def _parse_row(row: dict[str, str]) -> JournalEntry:
    """The journal entry of a row: n.a becomes None, the ml and live values stay text as they are.

    - in_progress: a new entry of its position, its date_time none. any value a review set in it is not read, as the
      walk page fills it
    """
    if row["reading_status"] == IN_PROGRESS:
        return JournalEntry(row["spot"], room=row["room"], bench=row["bench"])
    live = {metric: _parse_value(row[metric]) for metric in METRICS}
    return JournalEntry(
        spot=row["spot"],
        room=row["room"],
        bench=row["bench"],
        date_time=datetime.fromisoformat(row["date_time"]).astimezone(TIMEZONE),
        device=row["device"],
        ml=_parse_value(row["ml"]),
        remarks=row["remarks"],
        reading_status=row["reading_status"],
        **live,
    )


def _parse_value(text: str) -> str | None:
    return None if text == NOT_AVAILABLE else text
