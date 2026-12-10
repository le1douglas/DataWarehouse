"""A file submitted to its dataset's folder of the user files, then its load: what every web app's Submit shares,
nothing of how it is shown, nor of how the file is written (the web app's own).

- only once the file is written, the submission is loaded, a run of load_dataset
- published: on_published is called, such as a walk's csv removed. anything else: the file stays, to be fixed and
  submitted again
- the load is the server's, not the page's: one per key at a time, found again by a page opened while it runs
  (get_running_submission)
- the load's steps kept as they come (steps): a page opened while it runs shows where it stands at once
"""

import asyncio
import logging
import shutil
from abc import ABC, abstractmethod
from collections.abc import Callable
from pathlib import Path

import httpx

from _shared.core.warehouse import load_dataset
from _shared.core.warehouse.load_outcome import LoadOutcome, read_load_outcome
from _shared.core.warehouse.load_step import FIRST_LOAD_STEPS, LoadStep
from _shared.core.work_in_progress_csv import WorkInProgressCsv
from _shared.settings import USER_FILES_MOUNT

logger = logging.getLogger(__name__)


def get_submit_dir(dataset: str) -> Path:
    """The dataset's folder of the user files, which its loads read: USER_FILES_MOUNT/<dataset>. Made when a file is
    copied there."""
    return USER_FILES_MOUNT / dataset


class Submission(ABC):
    """One submission of a draft, a file named file_name in its dataset's folder of the user files, and its load.

    - key: the draft's, what runs one load at a time, unique across the web apps: <dataset>/<name>, such as
      journal_entries/morning or grosens_readings/draft
    - target: the file, get_submit_dir/file_name, written by the web app before start_load, such as a copy of its
      draft (copy)
    - on_published: called once the load is published
    - each subclass writes its file (write): one without it cannot be made
    """

    def __init__(
        self, draft: WorkInProgressCsv, file_name: str, on_published: Callable[[], None] = lambda: None
    ) -> None:
        self.key = _get_key(draft)
        self.dataset = draft.DATASET
        self.target = get_submit_dir(self.dataset) / file_name
        self._on_published = on_published
        self._load_task: asyncio.Task[LoadOutcome] | None = None
        self._steps: tuple[LoadStep, ...] = ()

    @property
    def steps(self) -> tuple[LoadStep, ...]:
        """The load's steps as last read, in order: none before start_load, then FIRST_LOAD_STEPS until the run is
        first looked at.

        - read by whoever shows them, as often as it likes: the submission calls no one when they change
        - kept once the load ends: the steps it ended with
        """
        return self._steps

    @abstractmethod
    def write(self) -> None:
        """Writes the file to target, overwriting one there, before start_load. The subclass's.

        - OSError: a file could not be written
        - ValueError: what is written cannot be, such as a header not recognized
        """

    def copy(self, source: Path) -> None:
        """Copies source to target as it is, such as the web app's draft, overwriting a file there. Makes the folder
        of target when missing."""
        self.target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, self.target)

    def is_overwriting(self) -> bool:
        """Whether the file is already there, which writing it overwrites."""
        return self.target.exists()

    def start_load(self) -> None:
        """Starts the load of the file written: the key's running submission until the load ends, whether or not
        anything waits for it.

        - RuntimeError: a load of the key runs already
        """
        if self.key in _running_submissions:
            raise RuntimeError(f"a load of {self.key} runs already")
        self._steps = FIRST_LOAD_STEPS
        self._load_task = asyncio.create_task(self._load(), name=f"load of {self.target.name}")
        _running_submissions[self.key] = self
        self._load_task.add_done_callback(lambda _: _running_submissions.pop(self.key))

    async def wait_for_load(self) -> LoadOutcome:
        """Waits for the load started to end, and returns its outcome. Once ended, the outcome at once.

        - shielded: a caller that stops waiting, such as a page closed, does not stop the load
        - RuntimeError: no load started
        """
        if self._load_task is None:
            raise RuntimeError(f"no load of {self.target.name} started")
        return await asyncio.shield(self._load_task)

    async def _load(self) -> LoadOutcome:
        """Loads the file written, waits for the load to end, and calls on_published when it is published.

        - its end logged, as the page that shows it may be gone: a warning when there is no report
        """
        try:
            report = await load_dataset.load_file(self.dataset, self.target, on_steps=self._set_steps)
        except (httpx.HTTPError, TimeoutError) as error:
            logger.warning("%s: not loaded: %r", self.target.name, error)
            return LoadOutcome(headline=f"Not loaded: {error}", is_reported=False)
        if report is None:
            logger.warning("%s: the load ended with no report", self.target.name)
            return LoadOutcome(
                headline="The load ended with no report: Airflow's log of report_failures says why", is_reported=False
            )
        outcome = read_load_outcome(report)
        logger.info("%s: %s", self.target.name, outcome.headline)
        if outcome.is_published:
            self._on_published()
        return outcome

    def _set_steps(self, steps: tuple[LoadStep, ...]) -> None:
        self._steps = steps


# the submission of each key whose load runs, until the load ends
# - module level, the whole server's: one load per key, whichever tab submits it
# - not in app.storage, which keeps only json: a submission is not
# - also the reference to the load's task while it runs, which keeps it from being garbage collected
_running_submissions: dict[str, Submission] = {}


def get_running_submission(draft: WorkInProgressCsv) -> Submission | None:
    """The draft's submission whose load runs, or None when none runs: for a page opened while it runs, such as after
    a refresh or in another tab, to wait for it too (wait_for_load)."""
    return _running_submissions.get(_get_key(draft))


def _get_key(draft: WorkInProgressCsv) -> str:
    """The draft's key among the submissions of every web app, <dataset>/<name>: one load per draft at a time."""
    return f"{draft.DATASET}/{draft.name}"
