"""A journal entry: one reading and its metadata, one row of the walk's csv. No UI and no file, so it is tested without
a browser.

One per absolute position of the walk, filled in any order: what its card shows and what the csv writes, as it is. It
is the same entry before and after it is confirmed, only stamped. Every rule of what a journal entry needs, by its
reading_status, is here. The csv, its file, is journal_entry_csv.py.

Every field is text, as the csv stores it: none of them is reckoned with, so a value the review set, such as 2x, is
shown and written again as it is. Staging judges it. "" is not filled yet, n.a not taken.
"""

from dataclasses import dataclass, replace
from datetime import datetime
from typing import ClassVar

from _shared.core.work_in_progress_row import MEASURED, NOT_AVAILABLE, SKIPPED, WorkInProgressRow, is_set
from _shared.settings import TIMEZONE

# the live values, by the name the pen gives them
METRICS = ("ph", "ec", "temperature")
# the most digits of an ml, the mask of its field: up to 9999, so staging's range test still judges it
ML_DIGITS = 4
# the decimals of each live value, kept as text when the pen sends it
DECIMALS = {"ph": 2, "ec": 2, "temperature": 1}

# room, bench and spot: which journal entry of the walk it is, its key
type AbsolutePosition = tuple[str, ...]


@dataclass
class JournalEntry(WorkInProgressRow):
    """One reading at a spot of a room.

    - live values (ph, ec, temperature): empty until the pen sends one, n.a for one it has not got. with its DECIMALS
    - ml, remarks: typed by the user, empty for none. remarks is optional
    - read from the csv as it is: an unconfirmed one too, with what the review or a Submit that failed set in it
    - reading_status: in_progress, until it is confirmed (measured) or skipped
    - date_time, device: stamped when it is confirmed or skipped, with its reading_status
    - confirmed: not in_progress (is_in_progress). measured or skipped
    """

    KEY_COLUMNS: ClassVar[tuple[str, ...]] = ("room", "bench", "spot")

    device: str
    room: str
    bench: str
    spot: str
    ml: str
    ec: str
    ph: str
    temperature: str
    remarks: str

    def is_ready(self) -> bool:
        """It has what it needs to be confirmed.

        - with a reading (in_progress): the ml and every live value, none of them empty or n.a
        - without (skipped): nothing
        """
        if not self.has_reading():
            return True
        values = (self.ml, *(getattr(self, metric) for metric in METRICS))
        return all(is_set(value) for value in values)

    def has_reading(self) -> bool:
        """It has a reading: ml and live values. Every reading_status but skipped, in_progress too."""
        return self.reading_status != SKIPPED

    def make_skipped(self) -> "JournalEntry":
        """A copy of it, skipped, as it is written: stamped now, its remarks kept.

        A copy, so it is unchanged should the write fail.
        - no reading: no device, the ml and live values n.a, not taken
        - remarks of spaces only: none
        """
        skipped = replace(
            self,
            reading_status=SKIPPED,
            device="",
            remarks=self.remarks.strip(),
            ml=NOT_AVAILABLE,
            **dict.fromkeys(METRICS, NOT_AVAILABLE),
        )
        skipped.stamp(datetime.now(TIMEZONE))
        return skipped

    def receive_live_value(self, metric: str, value: float | None) -> None:
        """A live value of the pen, kept as text with its DECIMALS. None: one the pen has not got, n.a."""
        setattr(self, metric, NOT_AVAILABLE if value is None else f"{value:.{DECIMALS[metric]}f}")

    def clear_live_values(self) -> None:
        """Every live value back to empty, as before the pen sent any."""
        for metric in METRICS:
            setattr(self, metric, "")

    def make_confirmed(self, device: str) -> "JournalEntry":
        """A copy of it, measured, as it is written: taken now by the device.

        A copy, so it is unchanged should the write fail.
        - remarks of spaces only: none
        """
        confirmed = replace(self, reading_status=MEASURED, device=device, remarks=self.remarks.strip())
        confirmed.stamp(datetime.now(TIMEZONE))
        return confirmed
