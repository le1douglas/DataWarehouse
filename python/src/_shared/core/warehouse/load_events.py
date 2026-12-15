"""Who hears a submission's load: its events, each announced once per load, on the server, to the dataset's hooks,
for every load, a page open or not (add_dataset_hooks), then each open page of the draft, to show it
(add_page_listener). Announced by the submission only (submission.py).
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from _shared.core.work_in_progress_csv import WorkInProgressCsv

# the type only: submission.py announces through this module
if TYPE_CHECKING:
    from _shared.core.warehouse.load_outcome import LoadOutcome
    from _shared.core.warehouse.submission import Submission

logger = logging.getLogger(__name__)


def _ignore_event(*_: object) -> None:
    """A load's event nobody hears."""


# eq=False: each listener is itself, so a page removes its own only
@dataclass(frozen=True, eq=False)
class LoadListener:
    """Who hears the load's events of a draft, each called once per load, on the server: the dataset's hooks, or a
    page. An event left out is not heard.

    - on_load_started: given the submission, its load just started
    - on_load_published: given the submission and its outcome, published
    - on_load_not_published: given the submission and its outcome, anything else: refused, failed, or no report
      (outcome.is_reported false)
    - a page's draws only: in its own client's context, which it enters itself
    """

    on_load_started: Callable[[Submission], None] = _ignore_event
    on_load_published: Callable[[Submission, LoadOutcome], None] = _ignore_event
    on_load_not_published: Callable[[Submission, LoadOutcome], None] = _ignore_event


# who hears the loads, by whose they are: one list each
# - a dataset's hooks under the dataset, for every load of its drafts, for as long as the server runs
# - a page's listeners under its draft's key (get_load_key), for as long as the page is open
# - module level, the whole server's, as the running submissions
_listeners: dict[str, list[LoadListener]] = {}


def get_load_key(draft: WorkInProgressCsv) -> str:
    """The draft's key among the loads of every web app, <dataset>/<name>, such as journal_entries/morning: one load
    per draft at a time, heard by the draft's pages."""
    return f"{draft.DATASET}/{draft.name}"


def add_dataset_hooks(dataset: str, hooks: LoadListener) -> None:
    """Registers what is done on every load of the dataset, whether or not a page is open, such as a file written
    once published. Once per dataset, by its web_app.py as the app starts, never by a page."""
    _listeners.setdefault(dataset, []).append(hooks)


def add_page_listener(draft: WorkInProgressCsv, listener: LoadListener) -> None:
    """Registers what an open page of the draft shows of its loads, until remove_page_listener, such as when the page
    closes."""
    _listeners.setdefault(get_load_key(draft), []).append(listener)


def remove_page_listener(draft: WorkInProgressCsv, listener: LoadListener) -> None:
    """The page no longer hears the draft's loads. One not registered: nothing."""
    listeners = _listeners.get(get_load_key(draft), [])
    if listener in listeners:
        listeners.remove(listener)


def announce(submission: Submission, call: Callable[[LoadListener], None]) -> None:
    """Calls each listener of the submission's load: the dataset's hooks first, then its draft's pages. Called by the
    submission only.

    - a listener that raises is logged, and the others still hear it: nothing of one stops the load or another
    - a copy of the lists: a listener may remove one as it is called
    """
    for listener in [*_listeners.get(submission.dataset, []), *_listeners.get(submission.key, [])]:
        try:
            call(listener)
        except Exception:
            logger.exception("%s: a listener of its load failed", submission.target.name)
