"""What differs per site and setup for the grosens_readings web app, not with the code: changed here, without touching
any logic. What every web app shares is in python/src/_shared/settings.py."""

import os
from datetime import date
from pathlib import Path

from _shared.settings import USER_FILES_MOUNT

# the flowering rooms, in the order of seed_rooms.csv: the morning rooms, then the afternoon ones
# - the app's own list, kept by hand in step with the seed (its rooms with assigned_stage flowering), as the walks'
#   rooms are (journal_entries/settings.py)
# - a change here changes the file's row count, which staging tests: 2 rows per room
FLOWERING_ROOMS = (
    "1.30",
    "1.29",
    "1.28",
    "1.27",
    "1.26",
    "1.25",
    "1.24",
    "0.31",
    "0.32",
    "0.33",
    "1.23",
    "1.22",
    "1.21",
    "1.20",
    "1.19",
    "1.18",
    "1.17",
    "0.27",
    "0.28",
    "0.29",
)


def get_work_in_progress_csv_path(day: date) -> Path:
    """The csv of the day's draft, grosens_readings_<yyyy-mm-dd>.csv.

    - in the work-in-progress volume (WORK_IN_PROGRESS_MOUNT), the web apps' subfolder: it outlives the container,
      and dev and prod each have their own
    """
    return Path(os.environ["WORK_IN_PROGRESS_MOUNT"]) / "webapps" / f"grosens_readings_{day:%Y-%m-%d}.csv"


# the folder Submit copies the day's draft to, <yyyy-mm-dd>.csv: the dataset's folder of the user files, which the
# loads read. made when missing
SUBMIT_DIR = USER_FILES_MOUNT / "grosens_readings"
