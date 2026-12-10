"""What differs per site and setup for the grosens_readings web app, not with the code: changed here, without touching
any logic. What every web app shares is in python/src/_shared/settings.py."""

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
