"""The journal entries web app, the drip and drain walks, as the server finds it (_shared/main.py). Every route under
/journal_entries, its folder's name: the walk chosen at /journal_entries (pages/home/home_page.py), then its page,
/journal_entries/<walk> (pages/walk/walk_page.py), and its review, /journal_entries/<walk>/review
(pages/walk_review/walk_review_page.py).

- the pages: imported for their @ui.page (noqa: F401)
- the logs: how each load ended (_shared/core/warehouse/submission.py)
"""

from journal_entries.core.journal_entry.journal_entry_csv import JournalEntryCsv
from journal_entries.pages.home import home_page  # noqa: F401
from journal_entries.pages.walk import walk_page  # noqa: F401
from journal_entries.pages.walk_review import walk_review_page  # noqa: F401

# the datasets the app writes a file of: the server reads their bronze columns as it starts
DATASETS = (JournalEntryCsv.DATASET,)
