"""What differs per site and setup, not with the code, and is the same for every web app: changed here, without
touching any logic. Each web app's own settings are in its folder (python/src/journal_entries/settings.py)."""

import os
from pathlib import Path
from zoneinfo import ZoneInfo

# read here, not from the container's clock, which falls back to UTC silently: an empty or unknown TZ stops the app
TIMEZONE = ZoneInfo(os.environ["TZ"])
# the version the home page shows: RELEASE in the env file, the git tag in prod, dev in dev
VERSION = os.environ["RELEASE"]
# the user files (USER_FILES_DIR in the env file), at the same path as in airflow: a load's file_path is relative to it
USER_FILES_MOUNT = Path(os.environ["USER_FILES_MOUNT"])
# Airflow's REST API, which a web app starts a load through (core/warehouse/load_dataset.py)
AIRFLOW_API_URL = os.environ["AIRFLOW_API_URL"]
