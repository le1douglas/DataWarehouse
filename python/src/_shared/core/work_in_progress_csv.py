"""A web app's work-in-progress csv: the draft of one unit of its dataset, such as a day or a walk, every row of the
unit from the start. The csv is the source of truth: an object is a view of a row, read from the csv, changed and
written back to its row by its key.

Here the file's format and mechanics, the same for every dataset: the columns, reading and writing, a row or a value
set by its key, the rows it is made with, the draft made ready for Submit. What a dataset fills its rows with is its
subclass's.
"""

import csv
import os
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path

from _shared.core.warehouse import bronze_columns
from _shared.settings import TIMEZONE

# the reading_status of a row not done yet: every row is made with it. every dataset of a web app has reading_status
IN_PROGRESS = "in_progress"
# a row's reading_status once done, of those staging accepts: taken, or skipped on purpose
MEASURED = "measured"
SKIPPED = "skipped"
# a value not taken: written in every value left empty as the draft is made ready (prepare_for_submit). null from
# staging on, why in reading_status. in the draft, empty is not typed yet
NOT_AVAILABLE = "n.a"
# a row's state and when it was set, in every dataset of a web app: set by the app, never a value of the row
_STATE_COLUMNS = ("reading_status", "date_time")


def format_date_time(date_time: datetime) -> str:
    """A date_time as every web app's csv writes it: ISO 8601 to the microsecond, with its offset, such as +01:00,
    TIMEZONE's when it was set, summer time included.

    - every row alike: isoformat without timespec drops the microseconds when they are 0
    - staging casts it to the microsecond, and takes local_date from the start of its text
    """
    return date_time.isoformat(timespec="microseconds")


class WorkInProgressCsv(ABC):
    """The draft of the name, <WORK_IN_PROGRESS_MOUNT>/<dataset>/<name>.csv, such as grosens_readings/2026-12-10.csv.

    - in the work-in-progress volume: it outlives a refresh and the container, and dev and prod each have their own
    - made when missing with one row per key of the unit (get_keys), in their order: its key, in_progress, every other
      value empty
    - only the web app works on it, one visitor at a time, so nothing guards against another program or writer. a few
      rows on a local disk, so it is read and written in the event loop
    - each subclass sets DATASET and KEY_COLUMNS, and gives the keys of its unit (get_keys): one without them cannot
      be made
    - every column can be set (update_row, update_value): which ones a person edits is the page's
    """

    # the dataset of the csv: its columns are those of its bronze table, brnz_<dataset>
    DATASET: str
    # the columns that find a row, such as room and room_side
    KEY_COLUMNS: tuple[str, ...]

    def __init__(self, name: str) -> None:
        self.name = name
        self.path = Path(os.environ["WORK_IN_PROGRESS_MOUNT"]) / self.DATASET / f"{name}.csv"

    @classmethod
    def get_columns(cls) -> tuple[str, ...]:
        """The columns of the csv, in its order: those of dw_bronze.brnz_<dataset>, read when the app started
        (bronze_columns)."""
        return bronze_columns.get(cls.DATASET)

    @classmethod
    def get_value_columns(cls) -> tuple[str, ...]:
        """The columns of a row's values, in the csv's order: every column but its key, reading_status and date_time.
        Each empty in a new row (_make_initial_row), so a row holds a value when one of them is set."""
        return tuple(column for column in cls.get_columns() if column not in (*cls.KEY_COLUMNS, *_STATE_COLUMNS))

    @classmethod
    def get_key(cls, row: dict[str, str]) -> tuple[str, ...]:
        """The key of a row, its KEY_COLUMNS' values, the key that finds it."""
        return tuple(row[column] for column in cls.KEY_COLUMNS)

    @abstractmethod
    def get_keys(self) -> list[tuple[str, ...]]:
        """Every key of the unit, in the csv's order: the rows the csv is made with. The subclass's."""

    def read_rows(self) -> list[dict[str, str]]:
        """Every row as it is on disk, every value as text. Made when missing.

        - ValueError: its header is not the bronze table's columns, in their order
        """
        self._create()
        with self.path.open(newline="") as file:
            reader = csv.DictReader(file)
            if tuple(reader.fieldnames or ()) != self.get_columns():
                raise ValueError(f"header of {self.path.name} not recognized: {','.join(reader.fieldnames or ())}")
            return list(reader)

    def read_text(self) -> str:
        """The csv as it is on disk, made when missing."""
        self._create()
        return self.path.read_text()

    def is_complete(self) -> bool:
        """No row is in_progress: every row is done."""
        return all(row["reading_status"] != IN_PROGRESS for row in self.read_rows())

    def update_row(self, key: tuple[str, ...], values: dict[str, str]) -> dict[str, str]:
        """Sets the values in the row of the key, as they are given, by writing the csv again. Returns the row as
        written. The other rows, and the row's other columns, as they were.

        - any column. nothing else of the row changes: what a value means for its row is the caller's
        """
        rows = self.read_rows()
        row = self._find_row(rows, key)
        row.update(values)
        self._write_rows(rows)
        return row

    def reset_row(self, key: tuple[str, ...]) -> dict[str, str]:
        """Sets the row of the key back to the row it is made with: its key, in_progress, every other value empty.
        Returns the row as written."""
        return self.update_row(key, self._make_initial_row(key))

    def update_value(self, key: tuple[str, ...], column: str, value: str) -> dict[str, str]:
        """Sets the value of the column in the row of the key, as the subclass writes it, such as a decimal separator
        (_format_value): an update_row of one value. Returns the row as written."""
        return self.update_row(key, {column: self._format_value(value)})

    def prepare_for_submit(self) -> datetime:
        """Makes the draft ready for Submit, by writing the csv once. Returns the moment of the Submit, taken once.

        - first the dataset's own changes, given the rows and the moment (_prepare_for_submit_custom_rules)
        - then every value left empty n.a, in the value columns only (get_value_columns): not taken
        - again at each Submit: a value typed after one replaces its n.a, one cleared is n.a again
        """
        now = datetime.now(TIMEZONE)
        rows = self.read_rows()
        self._prepare_for_submit_custom_rules(rows, now)
        value_columns = self.get_value_columns()
        for row in rows:
            for column in value_columns:
                if row[column] == "":
                    row[column] = NOT_AVAILABLE
        self._write_rows(rows)
        return now

    def delete(self) -> None:
        """Removes the file: the next read makes it again, new."""
        self.path.unlink(missing_ok=True)

    def _format_value(self, value: str) -> str:
        """A value set as the csv writes it: as it is given, unless the subclass says otherwise."""
        return value

    def _prepare_for_submit_custom_rules(self, rows: list[dict[str, str]], now: datetime) -> None:
        """The dataset's changes to its rows, in place, as the draft is made ready for Submit, before n.a: none,
        unless the subclass says so."""

    def _find_row(self, rows: list[dict[str, str]], key: tuple[str, ...]) -> dict[str, str]:
        """The row of the key, among rows.

        - ValueError: none, such as a csv changed under a page left open
        """
        for row in rows:
            if self.get_key(row) == key:
                return row
        names = ", ".join(f"{column} {value}" for column, value in zip(self.KEY_COLUMNS, key, strict=True))
        raise ValueError(f"no row for {names}")

    def _make_initial_row(self, key: tuple[str, ...]) -> dict[str, str]:
        """The row of a key not done yet: its key, in_progress, every other value empty."""
        return (
            dict.fromkeys(self.get_columns(), "")
            | dict(zip(self.KEY_COLUMNS, key, strict=True))
            | {"reading_status": IN_PROGRESS}
        )

    def _write_rows(self, rows: list[dict[str, str]]) -> None:
        with self.path.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=self.get_columns(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)

    def _create(self) -> None:
        if not self.path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._write_rows([self._make_initial_row(key) for key in self.get_keys()])
