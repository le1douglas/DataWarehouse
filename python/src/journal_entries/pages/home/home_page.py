"""The page at /journal_entries, the web app's start: which walk, a button for each, to its page
(pages/walk/walk_page.py), and the settings."""

from nicegui import ui

from _shared.settings import VERSION
from _shared.ui.status_bar import StatusBar
from journal_entries.pages.home.ui.settings_dialog import SettingsDialog
from journal_entries.settings import WALKS


@ui.page("/journal_entries")
def draw_home_page() -> None:
    """Which walk: a button for each, to its page. The status bar: the version at its left, its gear opens the
    settings."""
    settings_dialog = SettingsDialog()
    status_bar = StatusBar()
    with status_bar.left:
        ui.label(VERSION).classes("text-sm text-gray-500")
    with status_bar.center:
        ui.label("Which walk?").classes("text-xl font-bold")
    with status_bar.right:
        ui.button(icon="settings", on_click=settings_dialog.open).props("flat round")
    with ui.column().classes("w-full items-center"):
        for name in WALKS:
            ui.button(
                f"{name.capitalize()} walk", on_click=lambda name=name: ui.navigate.to(f"/journal_entries/{name}")
            )
