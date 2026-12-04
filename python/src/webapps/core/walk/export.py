"""The export of a walk's csv, then the load of the export: everything the review page's Export does, nothing of how
it is shown.

- the csv copied to EXPORT_DIR, named by today and the walk, <yyyy-mm-dd>-<walk>.csv
- temporary: the same csv in the old format too, in OLD_EXPORT_DIR under the same name
- only once both are written, the export is loaded, a run of load_dataset
- published: the csv is emptied for the walk's next pass. anything else: it stays, to be fixed and exported again
"""

from datetime import datetime
from pathlib import Path

import httpx

from webapps.core.journal_entry.journal_entry_csv import JournalEntryCsv
from webapps.core.journal_entry.to_old_journal_entries import write_old_journal_entries
from webapps.core.walk.walk import Walk
from webapps.core.warehouse import load_dataset
from webapps.core.warehouse.load_outcome import LoadOutcome, read_load_outcome
from webapps.settings import EXPORT_DIR, OLD_EXPORT_DIR, TIMEZONE, WALKS

# the dataset of load_dataset a walk's export is
DATASET = "journal_entries"
# temporary, while the load report is tried out: export allowed always, complete walk or not, and after a published
# load
EXPORT_ALWAYS = True


def is_export_allowed(walk_name: str, journal: JournalEntryCsv) -> bool:
    """Whether the walk's csv may be exported: only once the walk is complete.

    - not read with EXPORT_ALWAYS: Walk parses the values, and a test csv holds ones it cannot, such as ml 3.5
    """
    return EXPORT_ALWAYS or Walk(WALKS[walk_name], journal).is_complete()


class Export:
    """One export of the walk's csv, today's: its two files, then its load. Made for each export, so today is the day
    it is made."""

    def __init__(self, walk_name: str, journal: JournalEntryCsv) -> None:
        self._walk_name = walk_name
        self._journal = journal
        file_name = f"{datetime.now(TIMEZONE):%Y-%m-%d}-{walk_name}.csv"
        self.target = EXPORT_DIR / file_name
        self.old_target = OLD_EXPORT_DIR / file_name

    def get_existing_targets(self) -> list[Path]:
        """The files of today's export of the walk already there, which writing it overwrites."""
        return [path for path in (self.target, self.old_target) if path.exists()]

    def write(self) -> None:
        """Writes both files, overwriting any there.

        - OSError: a file could not be written
        - ValueError: a row the old format cannot place, as its room, bench or spot is not of the walk
        """
        self._journal.export(self.target)
        write_old_journal_entries(self._journal.read_rows(), WALKS[self._walk_name], self.old_target)

    async def load(self) -> LoadOutcome:
        """Loads the file written, waits for the load to end, and empties the csv when it is published."""
        try:
            report = await load_dataset.load_file(DATASET, self.target)
        except (httpx.HTTPError, TimeoutError) as error:
            return LoadOutcome(headline=f"Not loaded: {error}", is_reported=False)
        if report is None:
            return LoadOutcome(
                headline="The load ended with no report: Airflow's log of report_failures says why", is_reported=False
            )
        outcome = read_load_outcome(report)
        if outcome.is_published:
            self._journal.empty()
        return outcome
