"""The web apps, one server for all of them, each in its own folder:

- journal_entries: the walk chosen at / (pages/home/home_page.py), then its page, /walk/<walk>
  (pages/walk/walk_page.py), and its review, /walk/<walk>/review (pages/walk_review/walk_review_page.py)
- grosens: an empty page at /grosens (pages/home/home_page.py), for now

Each page registers its route with @ui.page when its module is imported: here, before ui.run.
"""

import logging
from pathlib import Path

from nicegui import ui

# the *_page modules (noqa: F401): imported for their @ui.page
from _shared.core.warehouse import bronze_columns
from grosens.pages.home import home_page as grosens_home_page  # noqa: F401
from journal_entries.core.journal_entry.journal_entry_csv import DATASET
from journal_entries.pages.home import home_page  # noqa: F401
from journal_entries.pages.walk import walk_page  # noqa: F401
from journal_entries.pages.walk_review import walk_review_page  # noqa: F401

# __mp_main__: the reload process of ui.run imports this module under that name
if __name__ in {"__main__", "__mp_main__"}:
    # the apps' own info lines in the container's log too, such as how each load ended
    # (journal_entries/core/walk/submission.py)
    # - httpx warnings only: its info is a line per request, one every POLL_INTERVAL while a load runs
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    # the csv's columns, once per start: in __main__ only, so the reload process inherits them and a reload does not
    # read them again. no answer from Airflow raises: the app does not start
    if __name__ == "__main__":
        bronze_columns.read_at_start(DATASET)
    # - show=False: there is no browser in the container to open
    # - the reload polls python/src only, not the whole repo (the working directory), so a save comes through at once
    # - *.js too: journal_entries/pages/walk/ui/one_pen.js is read when its module is imported
    # - *.vue: journal_entries/pages/walk_review/ui/failure_tooltip.vue
    ui.run(
        title="Web apps",
        show=False,
        uvicorn_reload_dirs=str(Path(__file__).parents[1]),
        uvicorn_reload_includes="*.py, *.js, *.vue",
    )
