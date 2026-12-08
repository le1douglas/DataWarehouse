"""The web app: the walk chosen at / (pages/home/home_page.py), then its page, /walk/<walk> (pages/walk/walk_page.py),
and its review, /walk/<walk>/review (pages/walk_review/walk_review_page.py).

Each page registers its route with @ui.page when its module is imported: here, before ui.run.
"""

import logging
from pathlib import Path

from nicegui import ui

from webapps.core.journal_entry.journal_entry_csv import DATASET
from webapps.core.warehouse import bronze_columns

# imported for their @ui.page
from webapps.pages.home import home_page  # noqa: F401
from webapps.pages.walk import walk_page  # noqa: F401
from webapps.pages.walk_review import walk_review_page  # noqa: F401

# __mp_main__: the reload process of ui.run imports this module under that name
if __name__ in {"__main__", "__mp_main__"}:
    # the app's own info lines in the container's log too, such as how each load ended (core/walk/submission.py)
    # - httpx warnings only: its info is a line per request, one every POLL_INTERVAL while a load runs
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    # the csv's columns, once per start: in __main__ only, so the reload process inherits them and a reload does not
    # read them again. no answer from Airflow raises: the app does not start
    if __name__ == "__main__":
        bronze_columns.read_at_start(DATASET)
    # - show=False: there is no browser in the container to open
    # - the reload polls python/src only, not the whole repo (the working directory), so a save comes through at once
    # - *.js too: pages/walk/ui/one_pen.js is read when its module is imported
    # - *.vue: pages/walk_review/ui/failure_tooltip.vue
    ui.run(
        title="Web apps",
        show=False,
        uvicorn_reload_dirs=str(Path(__file__).parents[1]),
        uvicorn_reload_includes="*.py, *.js, *.vue",
    )
