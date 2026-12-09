"""The grosens_readings web app, as the server finds it (_shared/main.py): an empty page at /grosens_readings
(pages/home/home_page.py), for now.

- the pages: imported for their @ui.page (noqa: F401)
"""

from grosens_readings.pages.home import home_page  # noqa: F401

# the datasets the app writes a file of: none yet
DATASETS: tuple[str, ...] = ()
