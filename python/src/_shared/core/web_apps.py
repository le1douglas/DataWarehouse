"""The web apps, found by their folders: every folder of python/src without a leading _, each a web app of the same
name, its routes under /<name> (docs/CODING_STANDARDS.md, Web apps). A new one needs nothing changed in _shared.

- _ and .: _shared, __pycache__ and the like, not web apps
"""

from pathlib import Path

# python/src
SRC_DIR = Path(__file__).parents[2]


def get_web_app_names() -> list[str]:
    """The name of every web app, its folder's, in alphabetical order."""
    return sorted(
        folder.name for folder in SRC_DIR.iterdir() if folder.is_dir() and not folder.name.startswith(("_", "."))
    )
