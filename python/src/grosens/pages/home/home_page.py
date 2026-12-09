"""The page at /grosens: the grosens web app's start, an empty page for now."""

from nicegui import ui

from _shared.settings import VERSION
from _shared.ui.status_bar import StatusBar


@ui.page("/grosens")
def draw_home_page() -> None:
    """The status bar only: the version at its left, the app's name in its center."""
    status_bar = StatusBar()
    with status_bar.left:
        ui.label(VERSION).classes("text-sm text-gray-500")
    with status_bar.center:
        ui.label("Grosens").classes("text-xl font-bold")
