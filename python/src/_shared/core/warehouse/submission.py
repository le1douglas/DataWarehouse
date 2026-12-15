"""One submission of a draft: its file written to its dataset's folder of the user files (the draft's
get_submitted_file_path), then its load, a run of load_dataset. What every web app's Submit shares, nothing of how
it is shown.

- only once the file is written, the submission is loaded: the file, never the working file, which is deleted
- the load's events announced to whoever hears them (load_events.py)
- anything but published: the file stays, to be fixed and submitted again
- the load is the server's, not the page's: one per key at a time, whether or not a page waits for it, found by a
  page opened while it runs (get_running_submission)
- the load's steps kept as they come (steps): a page opened while it runs shows where it stands at once
"""

import asyncio
import logging
import shutil
from datetime import datetime

import httpx

from _shared.core.warehouse import load_dataset
from _shared.core.warehouse.load_events import announce, get_load_key
from _shared.core.warehouse.load_outcome import LoadOutcome, read_load_outcome
from _shared.core.warehouse.load_step import FIRST_LOAD_STEPS, LoadStep
from _shared.core.work_in_progress_csv import WorkInProgressCsv

logger = logging.getLogger(__name__)


class Submission:
    """One submission of a draft, made at moment: its file in its dataset's folder of the user files, and its load.

    - key: the draft's, what runs one load at a time, unique across the web apps: <dataset>/<name>, such as
      journal_entries/morning or grosens_readings/grosens
    - target: the draft's submitted file of the moment's day (get_submitted_file_path), written before start_load
      (write): the load reads it alone, so no edit of the draft reaches it
    """

    def __init__(self, draft: WorkInProgressCsv, moment: datetime) -> None:
        self.key = get_load_key(draft)
        self.dataset = draft.DATASET
        self.target = draft.get_submitted_file_path(moment.date())
        self._draft = draft
        # the load's task, kept from garbage collection while it runs: how it ends is heard, never awaited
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

    def write(self) -> None:
        """Copies the draft's working file to target as it is, overwriting a file there, then deletes the working
        file, before start_load: nothing added on the way. Makes the folder of target when missing.

        - the working file made again from target at its next read or write (WorkInProgressCsv._create)
        - OSError: the file could not be written, or the working file deleted
        """
        self.target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self._draft.path, self.target)
        self._draft.delete()

    def is_overwriting(self) -> bool:
        """Whether the file is already there, which writing it overwrites."""
        return self.target.exists()

    def start_load(self) -> None:
        """Starts the load of the file written: the key's running submission until the load ends, whether or not
        anything waits for it. Announces on_load_started.

        - RuntimeError: a load of the key runs already
        """
        if self.key in _running_submissions:
            raise RuntimeError(f"a load of {self.key} runs already")
        self._steps = FIRST_LOAD_STEPS
        self._load_task = asyncio.create_task(self._load(), name=f"load of {self.target.name}")
        _running_submissions[self.key] = self
        announce(self, lambda listener: listener.on_load_started(self))

    async def _load(self) -> LoadOutcome:
        """Loads the file written, waits for the load to end, then announces how it ended: on_load_published or
        on_load_not_published, with its outcome.

        - ended before the announcement: no longer the key's running submission, so a Submit it starts is a new load
        - stopped, such as the server shut down: nothing announced
        """
        try:
            outcome = await self._read_outcome()
        finally:
            _running_submissions.pop(self.key, None)
        if outcome.is_published:
            announce(self, lambda listener: listener.on_load_published(self, outcome))
        else:
            announce(self, lambda listener: listener.on_load_not_published(self, outcome))
        return outcome

    async def _read_outcome(self) -> LoadOutcome:
        """Loads the file written, waits for the load to end, and returns how it ended.

        - its end logged, as no page may show it: a warning when there is no report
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
    a refresh or in another tab, to follow it too, its end heard as its events (add_page_listener)."""
    return _running_submissions.get(get_load_key(draft))
