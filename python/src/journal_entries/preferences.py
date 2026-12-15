"""What a person sets in the settings dialog of the home page, kept in NiceGUI's app.storage.general: one value for
every browser, kept across restarts. The fixed settings, changed only in code, are settings.py's.

- here, not in settings.py: settings.py is read by core/, which never imports NiceGUI
"""

from nicegui import app

from journal_entries.settings import DEFAULT_ALWAYS_ALLOW_REVIEW, DEFAULT_PEN

# the keys in app.storage.general
_PEN_KEY = "pen"
_ALWAYS_ALLOW_REVIEW_KEY = "always_allow_review"


def get_pen() -> str:
    """The pen the walk page uses, a key of PENS, read as it opens: DEFAULT_PEN until the settings dialog sets one."""
    return app.storage.general.get(_PEN_KEY, DEFAULT_PEN)


def set_pen(pen: str) -> None:
    app.storage.general[_PEN_KEY] = pen


def get_always_allow_review() -> bool:
    """Whether a walk not complete may be reviewed and submitted, read at each check: DEFAULT_ALWAYS_ALLOW_REVIEW until
    the settings dialog sets it."""
    return app.storage.general.get(_ALWAYS_ALLOW_REVIEW_KEY, DEFAULT_ALWAYS_ALLOW_REVIEW)


def set_always_allow_review(always_allow_review: bool) -> None:
    app.storage.general[_ALWAYS_ALLOW_REVIEW_KEY] = always_allow_review
