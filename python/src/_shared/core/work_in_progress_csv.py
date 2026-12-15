"""A web app's work-in-progress csv: the draft of one unit of its dataset, such as a day or a walk, every row of the
unit from the start. The csv is the source of truth: a row object is a view of a row, read from the csv, changed and
written back to its row by its key.

Here the file's format and mechanics, the same for every dataset: the columns, its rows as objects (WorkInProgressRow,
work_in_progress_row.py), reading and writing, a row set by its key, the rows it is made with, the draft made ready for
Submit. What a dataset fills its rows with is its subclasses': its row class and its csv class.
"""

import csv
import os
from abc import ABC, abstractmethod
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from _shared.core.warehouse import bronze_columns
from _shared.core.work_in_progress_row import NOT_AVAILABLE, WorkInProgressRow
from _shared.settings import TIMEZONE


class WorkInProgressCsv[Row: WorkInProgressRow](ABC):
    """The draft of the name, <WORK_IN_PROGRESS_MOUNT>/<dataset>/<name>.csv, such as grosens_readings/2026-12-10.csv,
    each row a ROW.

    - in the work-in-progress volume: it outlives a refresh and the container, and dev and prod each have their own
    - made when missing with one row per key of the unit (get_keys), in their order: its key, in_progress, every other
      value empty (ROW.initial)
    - only the web app works on it, one visitor at a time, so nothing guards against another program or writer. a few
      rows on a local disk, so it is read and written in the event loop
    - each subclass sets DATASET and ROW, and gives the keys of its unit (get_keys): one without them cannot be made
    - the columns in the bronze table's order, whatever the order of ROW's fields
    - every field can be set (write_row): which ones a person edits is the page's
    """

    # the dataset of the csv: its columns are those of its bronze table, brnz_<dataset>
    DATASET: str
    # the class of its rows
    ROW: type[Row]

    def __init__(self, name: str) -> None:
        self.name = name
        self.path = Path(os.environ["WORK_IN_PROGRESS_MOUNT"]) / self.DATASET / f"{name}.csv"

    @classmethod
    def get_columns(cls) -> tuple[str, ...]:
        """The columns of the csv, in its order: those of dw_bronze.brnz_<dataset>, read when the app started
        (bronze_columns)."""
        return bronze_columns.get(cls.DATASET)

    @abstractmethod
    def get_keys(self) -> list[tuple[str, ...]]:
        """Every key of the unit, in the csv's order: the rows the csv is made with. The subclass's."""

    def read_rows(self) -> list[Row]:
        """Every row as it is on disk, every value as text. Made when missing.

        - ValueError: its header is not the bronze table's columns, in their order
        - TypeError: ROW and the csv differ, a column without a field or a field without a column
        """
        self._create()
        with self.path.open(newline="") as file:
            reader = csv.DictReader(file)
            if tuple(reader.fieldnames or ()) != self.get_columns():
                raise ValueError(f"header of {self.path.name} not recognized: {','.join(reader.fieldnames or ())}")
            return [self.ROW(**row) for row in reader]

    def read_row(self, key: tuple[str, ...]) -> Row:
        """The row of the key, as it is on disk.

        - ValueError: none, such as a csv changed under a page left open
        """
        return self._find_row(self.read_rows(), key)

    def read_text(self) -> str:
        """The csv as it is on disk, made when missing."""
        self._create()
        return self.path.read_text()

    def is_complete(self) -> bool:
        """No row is in_progress: every row is done."""
        return not any(row.is_in_progress() for row in self.read_rows())

    def write_row(self, row: Row) -> None:
        """Writes the row in place of the one of its key, as it is, by writing the csv again. The other rows as they
        were.

        - every field. nothing else of the row changes: what a value means for its row is the caller's
        - ValueError: no row of its key
        """
        rows = self.read_rows()
        rows[rows.index(self._find_row(rows, row.get_key()))] = row
        self._write_rows(rows)

    def reset_row(self, key: tuple[str, ...]) -> None:
        """Sets the row of the key back to the row it is made with: its key, in_progress, every other value empty."""
        self.write_row(self.ROW.initial(key))

    def format_value(self, value: str) -> str:
        """A value typed, as the csv writes it: as it is, unless the subclass says otherwise, such as a decimal
        separator."""
        return value

    def prepare_for_submit(self) -> datetime:
        """Makes the draft ready for Submit, by writing the csv once. Returns the moment of the Submit, taken once.

        - first the dataset's own changes, given the rows and the moment (_prepare_for_submit_custom_rules)
        - then every value left empty n.a, in the value columns only (ROW.get_value_columns): not taken
        - again at each Submit: a value typed after one replaces its n.a, one cleared is n.a again
        """
        now = datetime.now(TIMEZONE)
        rows = self.read_rows()
        self._prepare_for_submit_custom_rules(rows, now)
        value_columns = self.ROW.get_value_columns()
        for row in rows:
            for column in value_columns:
                if getattr(row, column) == "":
                    setattr(row, column, NOT_AVAILABLE)
        self._write_rows(rows)
        return now

    def delete(self) -> None:
        """Removes the file: the next read makes it again, new."""
        self.path.unlink(missing_ok=True)

    def _prepare_for_submit_custom_rules(self, rows: list[Row], now: datetime) -> None:
        """The dataset's changes to its rows, in place, as the draft is made ready for Submit, before n.a: none,
        unless the subclass says so."""

    def _find_row(self, rows: list[Row], key: tuple[str, ...]) -> Row:
        """The row of the key, among rows.

        - ValueError: none, such as a csv changed under a page left open
        """
        for row in rows:
            if row.get_key() == key:
                return row
        names = ", ".join(f"{column} {value}" for column, value in zip(self.ROW.KEY_COLUMNS, key, strict=True))
        raise ValueError(f"no row for {names}")

    def _write_rows(self, rows: list[Row]) -> None:
        """The rows as the csv, in the bronze table's columns' order."""
        with self.path.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=self.get_columns(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(asdict(row) for row in rows)

    def _create(self) -> None:
        if not self.path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._write_rows([self.ROW.initial(key) for key in self.get_keys()])
