"""The web apps, one server for all of them, each in its own folder of python/src (core/web_apps.py): its web_app.py
imported here, before ui.run, and the list of them at / (pages/home/home_page.py).

- web_app.py: imports the app's pages, each registering its route under /<name> with @ui.page, and names the datasets
  it writes (DATASETS)
- a new web app: a new folder with its web_app.py, nothing changed here
"""

import importlib
import logging

from nicegui import ui

# the home page (noqa: F401): imported for its @ui.page
from _shared.core.warehouse import bronze_columns
from _shared.core.web_apps import SRC_DIR, get_web_app_names
from _shared.pages.home import home_page  # noqa: F401

# every web app's web_app.py, by the name of its folder
WEB_APPS = [importlib.import_module(f"{name}.web_app") for name in get_web_app_names()]

# __mp_main__: the reload process of ui.run imports this module under that name
if __name__ in {"__main__", "__mp_main__"}:
    # the apps' own info and warning lines in the container's log too, such as a load whose report was not read
    # - httpx warnings only: its info is a line per request, one every POLL_INTERVAL per page following a load
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    # the columns of each dataset a web app writes, once per start: in __main__ only, so the reload process inherits
    # them and a reload does not read them again. no answer from Airflow raises: the server does not start
    if __name__ == "__main__":
        for web_app in WEB_APPS:
            for dataset in web_app.DATASETS:
                bronze_columns.read_at_start(dataset)
    # - show=False: there is no browser in the container to open
    # - the reload polls python/src only, not the whole repo (the working directory), so a save comes through at once
    # - *.js and *.vue too: an app's own elements, read when their module is imported
    ui.run(
        title="Web apps",
        show=False,
        uvicorn_reload_dirs=str(SRC_DIR),
        uvicorn_reload_includes="*.py, *.js, *.vue",
    )
