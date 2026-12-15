"""The journal entries web app, the drip and drain walks, as the server finds it (_shared/main.py). Every route under
/journal_entries, its folder's name: the walk chosen at /journal_entries (pages/home/home_page.py), then its page,
/journal_entries/<walk> (pages/walk/walk_page.py), and its review, /journal_entries/<walk>/review
(pages/walk_review/walk_review_page.py).

- the pages: imported for their @ui.page (noqa: F401)
- the logs: how each load ended (_shared/core/warehouse/submission.py), a listener that failed (load_events.py)
- the dataset's hooks, what is done on every load of a walk, a page open or not: temporary, the old format once
  published (core/journal_entry/to_old_journal_entries.py)
"""

from _shared.core.warehouse.load_events import LoadListener, add_dataset_hooks
from journal_entries.core.journal_entry.journal_entry_csv import JournalEntryCsv
from journal_entries.core.journal_entry.to_old_journal_entries import write_old_format
from journal_entries.pages.home import home_page  # noqa: F401
from journal_entries.pages.walk import walk_page  # noqa: F401
from journal_entries.pages.walk_review import walk_review_page  # noqa: F401

# the datasets the app writes a file of: the server reads their bronze columns as it starts
DATASETS = (JournalEntryCsv.DATASET,)

add_dataset_hooks(JournalEntryCsv.DATASET, LoadListener(on_load_published=write_old_format))
