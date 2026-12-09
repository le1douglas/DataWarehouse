"""The pen in the walk page: what the browser says of a OnePen passed on to it, a MockPen's timer, and the button
that connects either. The pens themselves are in core/pens.

- each link_ function made inside the page: its script, its events and its timer are of that page
- each returns what makes a button connect its pen: ConnectDialog's attach_connect
"""

from collections.abc import Callable
from pathlib import Path

from nicegui import ui
from nicegui.events import GenericEventArguments

from journal_entries.core.pens.mock_pen import SEND_INTERVAL, MockPen
from journal_entries.core.pens.one_pen import OnePen

# the browser's side of the OnePen: the chooser, the connection and the notifications
ONE_PEN_JS = (Path(__file__).parent / "one_pen.js").read_text()


def link_one_pen(pen: OnePen) -> Callable[[ui.button], None]:
    """The browser's events of the OnePen passed on to it. A button connects it through Chrome's chooser: in the
    browser, as Chrome opens the chooser only from a click."""
    ui.add_body_html(f"<script>{ONE_PEN_JS}</script>")
    ui.on("one_pen_connecting", lambda event: pen.receive_connecting(event.args["connecting"]))
    ui.on("one_pen_connected", lambda event: pen.receive_connected(event.args["name"]))
    ui.on("one_pen_disconnected", pen.receive_disconnected)
    ui.on("one_pen_error", lambda event: pen.receive_error(event.args["message"]))
    ui.on("one_pen_notify", lambda event: _pass_notification(pen, event))
    return lambda button: button.on("click", js_handler="() => connectOnePen()")


def link_mock_pen(pen: MockPen) -> Callable[[ui.button], None]:
    """The MockPen's live values sent every SEND_INTERVAL. A button connects it."""
    ui.timer(SEND_INTERVAL, pen.send_live_values)
    return lambda button: button.on_click(pen.connect)


def _pass_notification(pen: OnePen, event: GenericEventArguments) -> None:
    """The bytes of a notification, sent by the browser as hex."""
    pen.receive_notification(event.args["uuid"], bytes.fromhex(event.args["hex"]))
