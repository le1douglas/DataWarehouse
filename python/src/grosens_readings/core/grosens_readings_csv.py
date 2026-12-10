"""The csv of a day's draft of GroSens readings: one row per flowering room side, what the grid shows and edits, and
what Submit copies to the user files as it is.

What the dataset fills its rows with is here: the room sides, the decimal separator, the reading_status and
date_time set as the draft is made ready for Submit. The file's format and mechanics are the shared WorkInProgressCsv's.
"""

from datetime import date, datetime

from _shared.core.work_in_progress_csv import (
    MEASURED,
    NOT_AVAILABLE,
    SKIPPED,
    WorkInProgressCsv,
    format_date_time,
)
from grosens_readings.settings import FLOWERING_ROOMS

# the two halves of a room, each a row: left on benches 1 to 3, right on 5 to 7
ROOM_SIDES = ("left", "right")
# the decimal separator of the draft, the one staging reads: a , set becomes it (_format_value)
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
    - a row in_progress until Submit, whatever is typed: Submit makes the draft ready (prepare_for_submit), every row
      measured or skipped, date_time the Submit's moment, every value left empty n.a. again at each Submit
    - Submit copies it as it is: every value is set here, none on the way
    """

    # its bronze table is brnz_grosens_readings, and its submission a load of it (grosens_readings_submission.py)
    DATASET = "grosens_readings"
    KEY_COLUMNS = ("room", "room_side")

    def __init__(self) -> None:
        super().__init__(DRAFT_NAME)

    def get_keys(self) -> list[RoomSide]:
        """Every flowering room side, in the csv's order: each room of FLOWERING_ROOMS, left then right."""
        return [(room, side) for room in FLOWERING_ROOMS for side in ROOM_SIDES]

    def start_over_if_earlier(self, today: date) -> None:
        """Removes the draft when a row of it is of a day before today: the next read makes it again, new.

        - a row's day: the start of its date_time's text, as staging's local_date, the day of the last Submit. a draft
          never submitted has none, so it is of no day, and kept: it carries over to the next day
        - a draft of an earlier day never submitted is lost
        """
        days = {row["date_time"][:10] for row in self.read_rows() if row["date_time"]}
        if any(date.fromisoformat(day) < today for day in days):
            self.delete()

    def _format_value(self, value: str) -> str:
        """A , becomes ., the separator staging reads: a Dutch keyboard's number pad types ,. Every value of the row is
        a number."""
        return value.replace(",", _DECIMAL_SEPARATOR)

    def _prepare_for_submit_custom_rules(self, rows: list[dict[str, str]], now: datetime) -> None:
        """Every row measured with a value, skipped without one (each empty or n.a), date_time the Submit's moment on
        every row: one moment, so a file is always one day."""
        value_columns = self.get_value_columns()
        for row in rows:
            has_value = any(row[column] not in ("", NOT_AVAILABLE) for column in value_columns)
            row["reading_status"] = MEASURED if has_value else SKIPPED
            row["date_time"] = format_date_time(now)
