"""What differs per site and setup, not with the code: changed here, without touching any logic. But the pen and
always allow review, set in the settings dialog of the home page (get_pen, get_always_allow_review)."""

import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from nicegui import app


@dataclass(frozen=True)
class WalkSettings:
    """What a walk measures: its rooms in the order they are walked, and in every room the same benches and spots.

    In a room, every spot of a bench, then the next bench: the journal entries in the order they are taken.
    """

    rooms: tuple[str, ...]
    benches: tuple[str, ...]
    # as the csv writes them
    spots: tuple[str, ...]


# the walks, by the name in their url: the app's own lists
# - the rooms of each are those of its room_time in seed_rooms.csv
WALKS = {
    "morning": WalkSettings(
        rooms=("1.30", "1.29", "1.28", "1.27", "1.26", "1.25", "1.24", "0.31", "0.32", "0.33"),
        benches=("4",),
        spots=("drip_left", "drip_right", "drain_left", "drain_right"),
    ),
    "afternoon": WalkSettings(
        rooms=("1.23", "1.22", "1.21", "1.20", "1.19", "1.18", "1.17", "0.27", "0.28", "0.29"),
        benches=("4",),
        spots=("drip_left", "drip_right", "drain_left", "drain_right"),
    ),
    "mother": WalkSettings(
        rooms=("0.14", "0.15"),
        benches=("1", "2", "3", "4", "5", "6", "7", "8", "9", "10"),
        spots=("drip_left", "drain_left"),
    ),
}
# read here, not from the container's clock, which falls back to UTC silently: an empty or unknown TZ stops the app
TIMEZONE = ZoneInfo(os.environ["TZ"])
# the version the home page shows: RELEASE in the env file, the git tag in prod, dev in dev
VERSION = os.environ["RELEASE"]


def get_work_in_progress_csv_path(walk: str) -> Path:
    """The csv of the walk's journal entries confirmed, by the walk's name in WALKS. Its folder made when missing.

    - in the work-in-progress volume (WORK_IN_PROGRESS_MOUNT), the app's own subfolder: it outlives the container,
      and dev and prod each have their own
    """
    return Path(os.environ["WORK_IN_PROGRESS_MOUNT"]) / "webapps" / f"journal_entries_{walk}.csv"


# the user files (USER_FILES_DIR in the env file), at the same path as in airflow: a load's file_path is relative to it
USER_FILES_MOUNT = Path(os.environ["USER_FILES_MOUNT"])
# the folder the review page submits the csv of a walk to, <yyyy-mm-dd>-<walk>.csv: the app's subfolder of the user
# files, which the loads read. made when missing
SUBMIT_DIR = USER_FILES_MOUNT / "webapps" / "journal_entries"
# temporary: the folder the same submission writes the walk to in the old format
# (core/journal_entry/to_old_journal_entries.py)
# - next to SUBMIT_DIR, in the same user files (USER_FILES_DIR in the env file): dev and prod each have their own
OLD_SUBMIT_DIR = USER_FILES_MOUNT / "webapps" / "old_journal_entries"
# Airflow's REST API, which the review page starts a load through (core/warehouse/load_dataset.py)
AIRFLOW_API_URL = os.environ["AIRFLOW_API_URL"]





# every pen the walk page can use (core/pens), by the value the setting stores → its name in the settings dialog
PENS = {"one_pen": "OnePen", "mock_pen": "Mock pen"}
# the pen until the settings dialog sets one
DEFAULT_PEN = "one_pen"
# the key of the pen in app.storage.general: one value for every browser, kept across restarts
PEN_STORAGE_KEY = "pen"


def get_pen() -> str:
    """The pen the walk page uses, a key of PENS, read as it opens: DEFAULT_PEN until the settings dialog sets one."""
    return app.storage.general.get(PEN_STORAGE_KEY, DEFAULT_PEN)


def set_pen(pen: str) -> None:
    app.storage.general[PEN_STORAGE_KEY] = pen


# Review (walk page) and Submit (review page) allowed only once every journal entry of the walk is confirmed, until
# the settings dialog sets otherwise. True: allowed always, complete walk or not
# - set True to try out the load report on a test csv: the walk cannot parse its values, such as ml 3.5
DEFAULT_ALWAYS_ALLOW_REVIEW = False
# the key of always allow review in app.storage.general, as the pen's
ALWAYS_ALLOW_REVIEW_STORAGE_KEY = "always_allow_review"


def get_always_allow_review() -> bool:
    """Whether a walk not complete may be reviewed and submitted, read at each check: DEFAULT_ALWAYS_ALLOW_REVIEW until
    the settings dialog sets it."""
    return app.storage.general.get(ALWAYS_ALLOW_REVIEW_STORAGE_KEY, DEFAULT_ALWAYS_ALLOW_REVIEW)


def set_always_allow_review(always_allow_review: bool) -> None:
    app.storage.general[ALWAYS_ALLOW_REVIEW_STORAGE_KEY] = always_allow_review
