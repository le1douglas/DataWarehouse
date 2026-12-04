"""The web app: the walk chosen at / (pages/home/home_page.py), then its page, /walk/<walk> (pages/walk/walk_page.py),
and its review, /walk/<walk>/review (pages/walk_review/walk_review_page.py).

Each page registers its route with @ui.page when its module is imported: here, before ui.run.
"""

from pathlib import Path

from nicegui import ui

# imported for their @ui.page
from webapps.pages.home import home_page  # noqa: F401
from webapps.pages.walk import walk_page  # noqa: F401
from webapps.pages.walk_review import walk_review_page  # noqa: F401

# __mp_main__: the reload process of ui.run imports this module under that name
if __name__ in {"__main__", "__mp_main__"}:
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
