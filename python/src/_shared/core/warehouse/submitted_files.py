"""A draft's submitted files, in its dataset's folder of the user files: how they are named, and read back to start a
draft over. Nothing of a load.

- the name: the Submit's day and the draft (get_file_name), the same for every dataset
- a kept draft starts over the next day once submitted as it is (start_over_if_submitted_earlier), read from the
  submitted files, so here, the only place that knows their names
"""

import filecmp
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from _shared.core.work_in_progress_csv import WorkInProgressCsv
from _shared.settings import USER_FILES_MOUNT

# the day in a submitted file's name, yyyy-mm-dd
_DAY_PATTERN = r"(\d{4}-\d{2}-\d{2})"
# a stand-in for the day, to read the name's rule (get_file_name) back as a pattern
_DAY_PLACEHOLDER = "<day>"


def get_submit_dir(dataset: str) -> Path:
    """The dataset's folder of the user files, which its loads read: USER_FILES_MOUNT/<dataset>. Made when a file is
    copied there."""
    return USER_FILES_MOUNT / dataset


def get_file_name(draft_name: str, day: str) -> str:
    """The name of a draft's submitted file, <day>-<draft name>.csv, such as 2026-12-15-morning.csv: the day first, so
    files sort by day, the dataset already the folder.

    - day: the Submit's, yyyy-mm-dd, or a placeholder to show the rule, such as <yyyy-mm-dd>
    - a Submit the same day overwrites the file of the same draft only
    """
    return f"{day}-{draft_name}.csv"


@dataclass(frozen=True)
class SubmittedFile:
    """A file of a draft in its dataset's folder of the user files: the day its name gives, and its path."""

    day: date
    path: Path


def get_latest_submitted_file(draft: WorkInProgressCsv) -> SubmittedFile | None:
    """The draft's submitted file of the latest day, or None when it has none.

    - the draft's: a name of the rule (get_file_name) with its name, a real day. any other file of the folder left out
    """
    folder = get_submit_dir(draft.DATASET)
    if not folder.is_dir():
        return None
    pattern = re.escape(get_file_name(draft.name, _DAY_PLACEHOLDER)).replace(re.escape(_DAY_PLACEHOLDER), _DAY_PATTERN)
    files = []
    for path in folder.iterdir():
        match = re.fullmatch(pattern, path.name)
        day = _read_day(match[1]) if match else None
        if day is not None:
            files.append(SubmittedFile(day, path))
    return max(files, key=lambda file: file.day, default=None)


def start_over_if_submitted_earlier(draft: WorkInProgressCsv, today: date) -> None:
    """Removes the draft when it is identical to its latest submitted file and that file is of a day before today:
    the next read makes it again, new. The same for every dataset, called by each page that opens a draft, before it
    reads it.

    - submitted and left as it was, published or refused: starts over the next day
    - changed after its Submit, or never submitted, such as a walk past midnight: kept
    """
    latest = get_latest_submitted_file(draft)
    if latest is None or latest.day >= today or not draft.path.exists():
        return
    if filecmp.cmp(draft.path, latest.path, shallow=False):
        draft.delete()


def _read_day(text: str) -> date | None:
    """The day of yyyy-mm-dd, or None when it is no day, such as 2026-13-01."""
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None
