"""The csv of a day's draft of GroSens readings: one row per flowering room side, what the grid shows and edits, and
what Submit copies to the user files as it is.

What the dataset fills its rows with is here: the room sides, the reading_status and date_time set as the draft is
made ready for Submit. A row is a GrosensReading (grosens_reading.py). The file's format
and mechanics are the shared WorkInProgressCsv's.
"""

from datetime import datetime

from _shared.core.work_in_progress_csv import WorkInProgressCsv
from _shared.core.work_in_progress_row import MEASURED, SKIPPED
from grosens_readings.core.grosens_reading import GrosensReading
from grosens_readings.settings import FLOWERING_ROOMS

# the two halves of a room, each a row: left on benches 1 to 3, right on 5 to 7
ROOM_SIDES = ("left", "right")

# the draft's name, grosens_readings/grosens.csv: one file, whatever the day
DRAFT_NAME = "grosens"
# a row's key: its room and room side
type RoomSide = tuple[str, str]


class GrosensReadingsCsv(WorkInProgressCsv[GrosensReading]):
    """The draft of the day, grosens_readings/grosens.csv: 2 rows per flowering room, left then right, in
    FLOWERING_ROOMS' order.

    - one file, the draft worked on: kept after a Submit, so the day can be submitted again whole. it starts over the
      next day once submitted as it is (the shared start_over_if_submitted_earlier), so a new day starts empty
    - made with every row in_progress, its values and date_time empty, when missing
    - a row in_progress until Submit, whatever is typed: Submit makes the draft ready (prepare_for_submit), every row
      measured or skipped, date_time the Submit's moment, every value left empty n.a. again at each Submit
    - Submit copies it as it is: every value is set here, none on the way
    """

    # its bronze table is brnz_grosens_readings, and its submission a load of it (the shared Submission)
    DATASET = "grosens_readings"
    ROW = GrosensReading

    def __init__(self) -> None:
        super().__init__(DRAFT_NAME)

    def get_keys(self) -> list[RoomSide]:
        """Every flowering room side, in the csv's order: each room of FLOWERING_ROOMS, left then right."""
        return [(room, side) for room in FLOWERING_ROOMS for side in ROOM_SIDES]

    def _prepare_for_submit_custom_rules(self, rows: list[GrosensReading], now: datetime) -> None:
        """Every row measured with a value, skipped without one (each empty or n.a), date_time the Submit's moment on
        every row: one moment, so a file is always one day."""
        for row in rows:
            row.mark(MEASURED if row.has_value() else SKIPPED, now)
