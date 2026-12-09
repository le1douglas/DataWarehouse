"""The page at /: every web app, a link to its start, /<name>, under the name of its folder."""

from nicegui import ui

from _shared.core.web_apps import get_web_app_names
from _shared.settings import VERSION
from _shared.ui.status_bar import StatusBar


@ui.page("/")
def draw_home_page() -> None:
    """The status bar, the version at its left, then the web apps, one link each."""
    status_bar = StatusBar()
    with status_bar.left:
        ui.label(VERSION).classes("text-sm text-gray-500")
    with status_bar.center:
        ui.label("Web apps").classes("text-xl font-bold")
    with ui.column().classes("w-full items-center"):
        for name in get_web_app_names():
            ui.link(name, f"/{name}").classes("text-lg")
