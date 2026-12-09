"""The csv of a day's draft of GroSens readings: one row per flowering room side, what the grid shows and edits, and
what Submit copies to the user files.

Everything of the file's format is here: the columns, the rows, the decimal separator, the date_time with its offset.
"""

import csv
import re
from datetime import date, datetime
from pathlib import Path

from grosens_readings.settings import FLOWERING_ROOMS, get_work_in_progress_csv_path

# the dataset of the csv: its bronze table is brnz_grosens_readings, and its submission a load of it
# (grosens_readings_submission.py)
DATASET = "grosens_readings"
# the columns of the csv, in its order: brnz_grosens_readings' (docs/GROSENS_READINGS.md, Names)
# - the app's own list until brnz_grosens_readings exists. then bronze_columns.get(DATASET), as journal entries', with
#   DATASET in web_app.py's DATASETS
CSV_COLUMNS = ("date_time", "room", "room_side", "ec_min", "ec_max", "wc_min", "wc_max")
# the columns the grid edits: every other is the row's key, or stamped by Submit
VALUE_COLUMNS = ("ec_min", "ec_max", "wc_min", "wc_max")
# the two halves of a room, each a row: left on benches 1 to 3, right on 5 to 7
ROOM_SIDES = ("left", "right")
# a value as it may be typed: digits with at most one decimal separator, . or ,, and at least one digit. empty too
# - a separator alone is not a number: cast_select would make it null, so it would pass as nothing typed
_TYPED_VALUE = re.compile(r"(\d+[.,]?\d*|[.,]\d+)?")
# the decimal separator staging reads
_DECIMAL_SEPARATOR = "."

# a row's key: its room and room side
type RoomSide = tuple[str, str]


class GrosensReadingsCsv:
    """The draft of the day: 2 rows per flowering room, left then right, in FLOWERING_ROOMS' order.

    - made with every row, its values empty, when missing: a new day starts empty
    - date_time empty: stamped only on the copy Submit writes (write_submission)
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
            if tuple(reader.fieldnames or ()) != CSV_COLUMNS:
                raise ValueError(f"header of {self.path.name} not recognized: {','.join(reader.fieldnames or ())}")
            return list(reader)

    def update_value(self, room_side: RoomSide, column: str, value: str) -> None:
        """Sets the value of the column in the row of the room side, as it is given, by writing the csv again.

        - only the VALUE_COLUMNS: room and room_side are the key that finds the row
        """
        if column not in VALUE_COLUMNS:
            raise ValueError(f"{column} is not a column to set")
        rows = self.read_rows()
        for row in rows:
            if get_row_room_side(row) == room_side:
                row[column] = value
                self._write_rows(self.path, rows)
                return
        room, side = room_side
        raise ValueError(f"no row for room {room}, room side {side}")

    def write_submission(self, target: Path, date_time: datetime) -> None:
        """Writes every row to target, date_time stamped on each, overwriting a file there. Makes the folder of target
        when missing."""
        # ISO 8601 with its offset, such as +01:00: TIMEZONE's when it was stamped, summer time included
        stamp = date_time.isoformat(timespec="seconds")
        rows = [{**row, "date_time": stamp} for row in self.read_rows()]
        target.parent.mkdir(parents=True, exist_ok=True)
        self._write_rows(target, rows)

    def _create(self) -> None:
        if not self.path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._write_rows(self.path, [_make_empty_row(room_side) for room_side in get_room_sides()])

    def _write_rows(self, path: Path, rows: list[dict[str, str]]) -> None:
        with path.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=CSV_COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


def get_room_sides() -> list[RoomSide]:
    """Every flowering room side, in the csv's order: each room of FLOWERING_ROOMS, left then right."""
    return [(room, side) for room in FLOWERING_ROOMS for side in ROOM_SIDES]


def get_row_room_side(row: dict[str, str]) -> RoomSide:
    """The room side of a row, the key that finds it.

    - mirrored in JavaScript by the grid's getRowId (readings_grid.py)
    """
    return row["room"], row["room_side"]


def read_typed_value(text: str) -> str | None:
    """The value to write for a text typed in a cell, or None when it is not one: anything but digits with at most
    one decimal separator, a separator alone included.

    - a , becomes ., the separator staging reads: a Dutch keyboard's number pad types ,
    - nothing else checked, such as a range: staging judges it
    """
    if not _TYPED_VALUE.fullmatch(text):
        return None
    return text.replace(",", _DECIMAL_SEPARATOR)


def _make_empty_row(room_side: RoomSide) -> dict[str, str]:
    room, side = room_side
    return {column: "" for column in CSV_COLUMNS} | {"room": room, "room_side": side}
