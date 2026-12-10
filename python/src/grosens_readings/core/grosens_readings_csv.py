"""The csv of a day's draft of GroSens readings: one row per flowering room side, what the grid shows and edits, and
what Submit copies to the user files as it is.

Everything of the file's format is here: the columns, the rows, the decimal separator, the date_time with its offset,
the reading_status.
"""

import csv
import re
import shutil
from datetime import date, datetime
from pathlib import Path

from _shared.core.warehouse import bronze_columns
from _shared.settings import TIMEZONE
from grosens_readings.settings import FLOWERING_ROOMS, get_work_in_progress_csv_path

# the dataset of the csv: its bronze table is brnz_grosens_readings, and its submission a load of it
# (grosens_readings_submission.py)
DATASET = "grosens_readings"
# the columns the grid edits: every other is the row's key, or set by the app
VALUE_COLUMNS = ("ec_min", "ec_max", "wc_min", "wc_max")
# a row's reading_status: in_progress in the draft only, until a value is typed (measured) or Submit skips it
IN_PROGRESS = "in_progress"
MEASURED = "measured"
SKIPPED = "skipped"
# the two halves of a room, each a row: left on benches 1 to 3, right on 5 to 7
ROOM_SIDES = ("left", "right")
# a value as it may be typed: digits 0 to 9 with at most one decimal separator, . or ,, and at least one digit. empty
# too. what staging cannot cast, cast_select makes null, so a pair of them would pass as nothing typed:
# - a separator alone is not a number
# - [0-9], not \d: python's \d matches the digits of every script, such as ３ or ٤, which staging cannot cast
_TYPED_VALUE = re.compile(r"([0-9]+[.,]?[0-9]*|[.,][0-9]+)?")
# the decimal separator staging reads
_DECIMAL_SEPARATOR = "."

# a row's key: its room and room side
type RoomSide = tuple[str, str]


class GrosensReadingsCsv:
    """The draft of the day: 2 rows per flowering room, left then right, in FLOWERING_ROOMS' order.

    - made with every row in_progress, its values and date_time empty, when missing: a new day starts empty
    - a row measured once a value of it is typed, in_progress again once every value of it is cleared, date_time
      when that was (update_value). skipped by Submit when still in_progress (skip_in_progress)
    - Submit copies it as it is (copy_to): every value is set here, none on the way
    - only this app works on it, so nothing guards against another program. a few rows on a local disk, so it is read
      and written in the event loop
    """

    def __init__(self, day: date) -> None:
        self.day = day
        self.path = get_work_in_progress_csv_path(day)

    def read_rows(self) -> list[dict[str, str]]:
        """Every row as it is on disk, every value as text."""
        self._create()
        with self.path.open(newline="") as file:
            reader = csv.DictReader(file)
            if tuple(reader.fieldnames or ()) != get_csv_columns():
                raise ValueError(f"header of {self.path.name} not recognized: {','.join(reader.fieldnames or ())}")
            return list(reader)

    def update_value(self, room_side: RoomSide, column: str, value: str) -> dict[str, str]:
        """Sets the value of the column in the row of the room side, as it is given, by writing the csv again. Returns
        the row as written.

        - only the VALUE_COLUMNS: room and room_side are the key that finds the row
        - the row measured, date_time now, while a value of it is there. in_progress, date_time empty, once none is
        """
        if column not in VALUE_COLUMNS:
            raise ValueError(f"{column} is not a column to set")
        rows = self.read_rows()
        for row in rows:
            if get_row_room_side(row) == room_side:
                row[column] = value
                if any(row[value_column] for value_column in VALUE_COLUMNS):
                    row |= {"reading_status": MEASURED, "date_time": format_date_time(datetime.now(TIMEZONE))}
                else:
                    row |= {"reading_status": IN_PROGRESS, "date_time": ""}
                self._write_rows(self.path, rows)
                return row
        room, side = room_side
        raise ValueError(f"no row for room {room}, room side {side}")

    def skip_in_progress(self, date_time: datetime) -> None:
        """Skips every row still in_progress, date_time stamped on each, by writing the csv again: the draft is then
        ready to submit. The other rows as they were."""
        rows = self.read_rows()
        for row in rows:
            if row["reading_status"] == IN_PROGRESS:
                row |= {"reading_status": SKIPPED, "date_time": format_date_time(date_time)}
        self._write_rows(self.path, rows)

    def copy_to(self, target: Path) -> None:
        """Copies the csv to target as it is, overwriting a file there. Makes the folder of target when missing."""
        self._create()
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.path, target)

    def _create(self) -> None:
        if not self.path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._write_rows(self.path, [_make_empty_row(room_side) for room_side in get_room_sides()])

    def _write_rows(self, path: Path, rows: list[dict[str, str]]) -> None:
        with path.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=get_csv_columns(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


def get_csv_columns() -> tuple[str, ...]:
    """The columns of the csv, in its order: those of dw_bronze.brnz_grosens_readings, read when the app started
    (bronze_columns)."""
    return bronze_columns.get(DATASET)


def get_room_sides() -> list[RoomSide]:
    """Every flowering room side, in the csv's order: each room of FLOWERING_ROOMS, left then right."""
    return [(room, side) for room in FLOWERING_ROOMS for side in ROOM_SIDES]


def format_date_time(date_time: datetime) -> str:
    """date_time as the csv writes it: ISO 8601 to the second, with its offset, such as +01:00, TIMEZONE's when it was
    set, summer time included."""
    return date_time.isoformat(timespec="seconds")


def get_row_room_side(row: dict[str, str]) -> RoomSide:
    """The room side of a row, the key that finds it.

    - mirrored in JavaScript by the grid's getRowId (readings_grid.py)
    """
    return row["room"], row["room_side"]


def read_typed_value(text: str) -> str | None:
    """The value to write for a text typed in a cell, or None when it is not one: anything but digits 0 to 9 with at
    most one decimal separator, a separator alone included.

    - a , becomes ., the separator staging reads: a Dutch keyboard's number pad types ,
    - nothing else checked, such as a range: staging judges it
    """
    if not _TYPED_VALUE.fullmatch(text):
        return None
    return text.replace(",", _DECIMAL_SEPARATOR)


def _make_empty_row(room_side: RoomSide) -> dict[str, str]:
    room, side = room_side
    return {column: "" for column in get_csv_columns()} | {
        "reading_status": IN_PROGRESS,
        "room": room,
        "room_side": side,
    }
