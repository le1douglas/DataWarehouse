"""What differs per site and setup for the journal entries web app, not with the code: changed here, without
touching any logic. The pen and always allow review, set in the settings dialog of the home page, are
preferences.py's: here only their defaults. What every web app shares is in python/src/_shared/settings.py.

- no NiceGUI: core/ reads it
"""

from dataclasses import dataclass

from _shared.settings import USER_FILES_MOUNT

# the app's name for people: at /, and in its pages' titles
TITLE = "Journal entries"


@dataclass(frozen=True)
class WalkSettings:
    """What a walk measures: which rooms, found by what they are, and in every room the same benches and spots.

    - assigned_stage and room_time: the rooms of ref_rooms (seed_rooms.csv) that are both, in walk order
      (_shared/core/warehouse/rooms.py). Together, as no one column finds the rooms of every walk
      (.scratch/webapps-shared-code/06_walk_names.md)
    - benches and spots: how the walk measures a room, not a fact of the room, so the app's. In a room, every spot of
      a bench, then the next bench: the journal entries in the order they are taken
    """

    assigned_stage: str
    room_time: str
    benches: tuple[str, ...]
    # as the csv writes them
    spots: tuple[str, ...]


# the walks, by the name in their url, /journal_entries/<walk>, and of their draft and submitted files
# - a name not taken by another page of the app, as its route would be the same
# - the name is the walk's, not made from its rooms: renaming one renames its url and files
WALKS = {
    "morning": WalkSettings(
        assigned_stage="flowering",
        room_time="morning",
        benches=("4",),
        spots=("drip_left", "drip_right", "drain_left", "drain_right"),
    ),
    "afternoon": WalkSettings(
        assigned_stage="flowering",
        room_time="afternoon",
        benches=("4",),
        spots=("drip_left", "drip_right", "drain_left", "drain_right"),
    ),
    "mother": WalkSettings(
        assigned_stage="mother",
        room_time="all_day",
        benches=("1", "2", "3", "4", "5", "6", "7", "8", "9", "10"),
        spots=("drip_left", "drain_left"),
    ),
}


# temporary: the folder the same submission writes the walk to in the old format
# (core/journal_entry/to_old_journal_entries.py)
# - next to the dataset's folder, in the same user files (USER_FILES_DIR in the env file): dev and prod each have
#   their own
OLD_SUBMIT_DIR = USER_FILES_MOUNT / "journal_entries__legacy"


# every pen the walk page can use (core/pens), by the value the setting stores → its name in the settings dialog
ONE_PEN = "one_pen"
MOCK_PEN = "mock_pen"
PENS = {ONE_PEN: "OnePen", MOCK_PEN: "Mock pen"}
# the pen until the settings dialog sets one (preferences.py)
DEFAULT_PEN = ONE_PEN

# Review (walk page) and Submit (review page) allowed only once every journal entry of the walk is confirmed, until
# the settings dialog sets otherwise (preferences.py). True: allowed always, complete walk or not
# - set True to try out the load report on a test csv: the walk cannot parse its values, such as ml 3.5
DEFAULT_ALWAYS_ALLOW_REVIEW = False
