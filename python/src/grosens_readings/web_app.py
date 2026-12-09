"""The grosens_readings web app, as the server finds it (_shared/main.py): one page, /grosens_readings
(pages/home/home_page.py), today's GroSens readings as a grid, and Submit.

- the pages: imported for their @ui.page (noqa: F401)
- the logs: how each load ended (_shared/core/warehouse/submission.py)
"""

from grosens_readings.pages.home import home_page  # noqa: F401

# the datasets the app writes a file of: none until brnz_grosens_readings exists, as the server reads their bronze
# columns as it starts (the csv's columns meanwhile: CSV_COLUMNS in core/grosens_readings_csv.py)
DATASETS: tuple[str, ...] = ()
