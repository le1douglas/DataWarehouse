"""The submission of a walk's csv, then the load of the submission: everything the review page's Submit does, nothing
of how it is shown.

- the csv copied to SUBMIT_DIR, named by today and the walk, <yyyy-mm-dd>-<walk>.csv
- temporary: the same csv in the old format too, in OLD_SUBMIT_DIR under the same name
- only once both are written, the submission is loaded, a run of load_dataset
- published: the csv is emptied for the walk's next pass. anything else: it stays, to be fixed and submitted again
- the load is the server's, not the page's: one per walk at a time, found again by a page opened while it runs
  (get_running_submission)
- the load's steps kept as they come (steps): a page opened while it runs shows where it stands at once
"""

import asyncio
import logging
from datetime import datetime

import httpx

from _shared.core.warehouse import load_dataset
from _shared.core.warehouse.load_outcome import LoadOutcome, read_load_outcome
from _shared.core.warehouse.load_step import FIRST_LOAD_STEPS, LoadStep
from _shared.settings import TIMEZONE
from journal_entries.core.journal_entry.journal_entry_csv import DATASET, JournalEntryCsv
from journal_entries.core.journal_entry.to_old_journal_entries import write_old_journal_entries
from journal_entries.core.walk.walk import Walk
from journal_entries.settings import OLD_SUBMIT_DIR, SUBMIT_DIR, WALKS, get_always_allow_review

logger = logging.getLogger(__name__)


def is_submit_allowed(walk_name: str, journal: JournalEntryCsv) -> bool:
    """Whether the walk's csv may be submitted, and so reviewed: only once the walk is complete, but always with
    always allow review set.

    - not read with always allow review set: Walk parses the values, and a test csv holds ones it cannot, such as
      ml 3.5
    """
    return get_always_allow_review() or Walk(WALKS[walk_name], journal).is_complete()


class Submission:
    """One submission of the walk's csv, today's: its two files, then its load. Made for each submission, so today is
    the day it is made."""

    def __init__(self, walk_name: str, journal: JournalEntryCsv) -> None:
        self._walk_name = walk_name
        self._journal = journal
        file_name = f"{datetime.now(TIMEZONE):%Y-%m-%d}-{walk_name}.csv"
        self.target = SUBMIT_DIR / file_name
        self.old_target = OLD_SUBMIT_DIR / file_name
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

    def is_overwriting(self) -> bool:
        """Whether today's submission of the walk is already there, which writing it overwrites.

        - only the csv in SUBMIT_DIR: the one in the old format is temporary, overwritten without asking
        """
        return self.target.exists()

    def write(self) -> None:
        """Writes both files, overwriting any there.

        - OSError: a file could not be written
        - ValueError: a row the old format cannot place, as its room, bench or spot is not of the walk
        """
        self._journal.copy_to(self.target)
        write_old_journal_entries(self._journal.read_rows(), WALKS[self._walk_name], self.old_target)

    def start_load(self) -> None:
        """Starts the load of the file written: the walk's running submission until the load ends, whether or not
        anything waits for it.

        - RuntimeError: a load of the walk runs already
        """
        if self._walk_name in _running_submissions:
            raise RuntimeError(f"a load of the {self._walk_name} walk runs already")
        self._steps = FIRST_LOAD_STEPS
        self._load_task = asyncio.create_task(self._load(), name=f"load of {self.target.name}")
        _running_submissions[self._walk_name] = self
        self._load_task.add_done_callback(lambda _: _running_submissions.pop(self._walk_name))

    async def wait_for_load(self) -> LoadOutcome:
        """Waits for the load started to end, and returns its outcome. Once ended, the outcome at once.

        - shielded: a caller that stops waiting, such as a page closed, does not stop the load
        - RuntimeError: no load started
        """
        if self._load_task is None:
            raise RuntimeError(f"no load of {self.target.name} started")
        return await asyncio.shield(self._load_task)

    async def _load(self) -> LoadOutcome:
        """Loads the file written, waits for the load to end, and empties the csv when it is published.

        - its end logged, as the page that shows it may be gone: a warning when there is no report
        """
        try:
            report = await load_dataset.load_file(DATASET, self.target, on_steps=self._set_steps)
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
            self._journal.empty()
        return outcome

    def _set_steps(self, steps: tuple[LoadStep, ...]) -> None:
        self._steps = steps


# the submission of each walk whose load runs, by the walk's name, until the load ends
# - module level, the whole server's: a walk has one csv, whichever tab submits it
# - not in app.storage, which keeps only json: a submission is not
# - also the reference to the load's task while it runs, which keeps it from being garbage collected
_running_submissions: dict[str, Submission] = {}


def get_running_submission(walk_name: str) -> Submission | None:
    """The walk's submission whose load runs, or None when none runs: for a page opened while it runs, such as after
    a refresh or in another tab, to wait for it too (wait_for_load)."""
    return _running_submissions.get(walk_name)
