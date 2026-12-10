"""The csv of a day's draft of GroSens readings: one row per flowering room side, what the grid shows and edits, and
what Submit copies to the user files as it is.

What the dataset fills its rows with is here: the room sides, the decimal separator, the date_time with its offset,
the reading_status. The file's format and mechanics are the shared WorkInProgressCsv's.
"""

import re
from datetime import date, datetime

from _shared.core.work_in_progress_csv import IN_PROGRESS, WorkInProgressCsv, format_date_time
from _shared.settings import TIMEZONE
from grosens_readings.settings import FLOWERING_ROOMS

# a row's reading_status once done: measured once a value of it is typed, skipped by Submit when still in_progress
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

# the draft's name, grosens_readings/draft.csv: one file, whatever the day
DRAFT_NAME = "draft"
# a row's key: its room and room side
type RoomSide = tuple[str, str]


class GrosensReadingsCsv(WorkInProgressCsv):
    """The draft of the day, grosens_readings/draft.csv: 2 rows per flowering room, left then right, in
    FLOWERING_ROOMS' order.

    - one file, the draft worked on: kept after a Submit, so the day can be submitted again whole. a draft of an
      earlier day is removed when the page opens (start_over_if_earlier), so a new day starts empty, and one file
      never holds two days
    - made with every row in_progress, its values and date_time empty, when missing
    - a row measured once a value of it is typed, in_progress again once every value of it is cleared, date_time
      when that was (update_value). skipped by Submit when still in_progress (skip_in_progress)
    - Submit copies it as it is: every value is set here, none on the way
    """

    # its bronze table is brnz_grosens_readings, and its submission a load of it (grosens_readings_submission.py)
    DATASET = "grosens_readings"
    EDITABLE_COLUMNS = ("ec_min", "ec_max", "wc_min", "wc_max")
    KEY_COLUMNS = ("room", "room_side")

    def __init__(self, day: date) -> None:
        """The draft, for the day the page works on: today, when it opens."""
        super().__init__(DRAFT_NAME)
        self.day = day

    def get_keys(self) -> list[RoomSide]:
        """Every flowering room side, in the csv's order: each room of FLOWERING_ROOMS, left then right."""
        return [(room, side) for room in FLOWERING_ROOMS for side in ROOM_SIDES]

    def start_over_if_earlier(self) -> None:
        """Removes the draft when a row of it is of a day before the day's: the next read makes it again, new.

        - a row's day: the start of its date_time's text, as staging's local_date. a row without one, in_progress,
          has none, so a draft with nothing typed is of no day, and kept
        - a draft of an earlier day never submitted is lost
        """
        days = {row["date_time"][:10] for row in self.read_rows() if row["date_time"]}
        if any(date.fromisoformat(day) < self.day for day in days):
            self.delete()

    def skip_in_progress(self, date_time: datetime) -> None:
        """Skips every row still in_progress, date_time stamped on each, by writing the csv again: the draft is then
        ready to submit. The other rows as they were."""
        rows = self.read_rows()
        for row in rows:
            if row["reading_status"] == IN_PROGRESS:
                row |= {"reading_status": SKIPPED, "date_time": format_date_time(date_time)}
        self._write_rows(rows)

    def _complete_row(self, row: dict[str, str]) -> None:
        """The row measured, date_time now, while a value of it is there. in_progress, date_time empty, once none is."""
        if any(row[column] for column in self.EDITABLE_COLUMNS):
            row |= {"reading_status": MEASURED, "date_time": format_date_time(datetime.now(TIMEZONE))}
        else:
            row |= {"reading_status": IN_PROGRESS, "date_time": ""}


def read_typed_value(text: str) -> str | None:
    """The value to write for a text typed in a cell, or None when it is not one: anything but digits 0 to 9 with at
    most one decimal separator, a separator alone included.

    - a , becomes ., the separator staging reads: a Dutch keyboard's number pad types ,
    - nothing else checked, such as a range: staging judges it
    """
    if not _TYPED_VALUE.fullmatch(text):
        return None
    return text.replace(",", _DECIMAL_SEPARATOR)
