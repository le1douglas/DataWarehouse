"""The csv of a walk's journal entries: one row per absolute position of the walk, from the start, what the walk page
reads and writes, the review grid edits, and Submit copies as it is.

Everything of the file's format is here: the columns, n.a, the date_time with its offset, the reading_status.
What a journal entry holds is journal_entry.py: the csv writes it as it is. Its ml and live values are text already,
the decimals of the pen's included: only None is n.a, so a row read and written again is unchanged.
"""

import csv
import shutil
from datetime import datetime
from pathlib import Path

from _shared.core.warehouse import bronze_columns
from _shared.settings import TIMEZONE
from journal_entries.core.journal_entry.journal_entry import IN_PROGRESS, METRICS, AbsolutePosition, JournalEntry
from journal_entries.settings import WalkSettings

# the dataset of the csv: its bronze table is brnz_journal_entries, and its submission a load of it (walk_submission.py)
DATASET = "journal_entries"
# the columns a review may set, by name: every other stays as the app wrote it
EDITABLE_COLUMNS = ("ml", "ec", "ph", "temperature", "remarks")
# a value not taken: None in a journal entry. never an empty string, so staging tells it from a value lost on the way
NOT_AVAILABLE = "n.a"


class JournalEntryCsv:
    """The csv at path of the walk: one row per absolute position of the walk, in walk order.

    It holds one walk, one csv for each: removed once the review page has submitted it. Made when missing with every
    row in_progress, its values empty: a walk starts empty. Only this app works on it, one visitor at a time, so
    nothing guards against another program or writer. A few rows on a local disk, so it is read and written in the
    event loop.
    - a row in_progress holds its key only: what is typed in its card is the page's, until it is confirmed or skipped
    - the walk page writes one row at a time, by its key. the review page sets values in place
    """

    def __init__(self, path: Path, walk: WalkSettings) -> None:
        self.path = path
        self._walk = walk

    def read_entries(self) -> dict[AbsolutePosition, JournalEntry]:
        """Every journal entry of the csv, by absolute position, in the csv's order: the walk's.

        - assumed, not checked: each absolute position is of the walk, and once only
        """
        entries = (_parse_row(row) for row in self._read_rows())
        return {entry.get_absolute_position(): entry for entry in entries}

    def write_entry(self, entry: JournalEntry) -> None:
        """Writes the entry to its row, found by its absolute position, by writing the csv again. The other rows as
        they were.

        - confirmed or skipped: every value of it. in_progress: its key only, every other value empty
        """
        rows = self._read_rows()
        _find_row(rows, entry.get_absolute_position()).update(_format_row(entry))
        self._write_rows(rows)

    def read_rows(self) -> list[dict[str, str]]:
        """Every row as it is on disk, every value as text."""
        return self._read_rows()

    def update_value(self, position: AbsolutePosition, column: str, value: str) -> None:
        """Sets the value of the column in the row of the absolute position, as it is given, by writing the csv
        again. The other values as they were.

        - only the EDITABLE_COLUMNS. room, bench and spot are the key that finds the row
        """
        if column not in EDITABLE_COLUMNS:
            raise ValueError(f"{column} is not a column to set")
        rows = self._read_rows()
        _find_row(rows, position)[column] = value
        self._write_rows(rows)

    def read_text(self) -> str:
        """The csv as it is on disk, made with its header when missing."""
        self._create()
        return self.path.read_text()

    def copy_to(self, target: Path) -> None:
        """Copies the csv to target as it is, overwriting a file there. Makes the folder of target when missing."""
        self._create()
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.path, target)

    def delete(self) -> None:
        """Removes the file: the next read makes it again, every row in_progress, for the walk's next pass."""
        self.path.unlink(missing_ok=True)

    def _read_rows(self) -> list[dict[str, str]]:
        self._create()
        with self.path.open(newline="") as file:
            reader = csv.DictReader(file)
            if tuple(reader.fieldnames or ()) != get_csv_columns():
                raise ValueError(f"header of {self.path.name} not recognized: {','.join(reader.fieldnames or ())}")
            return list(reader)

    def _write_rows(self, rows: list[dict[str, str]]) -> None:
        with self.path.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=get_csv_columns(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)

    def _create(self) -> None:
        if not self.path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._write_rows([_make_empty_row(position) for position in get_absolute_positions(self._walk)])


def get_csv_columns() -> tuple[str, ...]:
    """The columns of the csv, in its order: those of dw_bronze.brnz_journal_entries, read when the app started
    (bronze_columns)."""
    return bronze_columns.get(DATASET)


def get_absolute_positions(walk: WalkSettings) -> list[AbsolutePosition]:
    """Every absolute position of the walk, in walk order: rooms in their order, in each every spot of a bench, then
    the next bench."""
    return [(room, bench, spot) for room in walk.rooms for bench in walk.benches for spot in walk.spots]


def get_row_absolute_position(row: dict[str, str]) -> AbsolutePosition:
    """The absolute position of a row: its room, bench and spot, the key that finds it.

    - mirrored in JavaScript by the review grid's getRowId (review_grid.py)
    """
    return row["room"], row["bench"], row["spot"]


def format_value(value: str | None) -> str:
    """The ml or a live value as the csv writes it: as it is, n.a for none."""
    return NOT_AVAILABLE if value is None else value


def _find_row(rows: list[dict[str, str]], position: AbsolutePosition) -> dict[str, str]:
    """The row of the absolute position, among rows."""
    for row in rows:
        if get_row_absolute_position(row) == position:
            return row
    room, bench, spot = position
    raise ValueError(f"no row for room {room}, bench {bench}, spot {spot}")


def _make_empty_row(position: AbsolutePosition) -> dict[str, str]:
    """The row of a position not confirmed yet: its key, in_progress, every other value empty."""
    room, bench, spot = position
    return dict.fromkeys(get_csv_columns(), "") | {
        "reading_status": IN_PROGRESS,
        "room": room,
        "bench": bench,
        "spot": spot,
    }


def _format_row(entry: JournalEntry) -> dict[str, str]:
    """The row of an entry, every value as text: None is n.a. Not confirmed: its key only, as a new row."""
    if not entry.is_confirmed():
        return _make_empty_row(entry.get_absolute_position())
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
    return {column: row[column] for column in get_csv_columns()}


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
