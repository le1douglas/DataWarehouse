"""The page of a walk, /journal_entries/<walk>: the pen, the room selector, and the journal entries of the open
room, every spot of every bench of the walk (settings.py).

The walk is chosen before the pen is connected and the csv is read: each walk has its rooms and its own csv,
and moving to another walk loads another page, so the pen is connected again.

The walk page is used only with a pen connected: without one, a dialog that cannot be closed covers it, with
Connect pen, and goes once a pen connects. The page under it stays as it is: what is typed, and the live
values last received, until the pen that connects sends its own.

The walk page draws and asks; the walk (core/walk/walk.py) decides: which room is open, which entry is selected,
when a confirm is allowed, and every read and write of the csv. Each card (ui/journal_entry_card.py) is drawn
again after a selection, a confirm, a delete, and a move to another room (ui/room_selector.py).

The page knows nothing of the pen's bytes: the pen, a OnePen connected by the browser over Web Bluetooth
(core/pens/one_pen.py), gives it decoded values through callbacks. What the browser says of it reaches it through
the page (ui/pen_link.py).
"""

from datetime import datetime

from nicegui import events, ui

from _shared.core.warehouse.load_events import LoadListener
from _shared.core.warehouse.submission import get_running_submission
from _shared.core.warehouse.submitted_files import start_over_if_submitted_earlier
from _shared.settings import TIMEZONE
from _shared.ui.confirm_dialog import ConfirmDialog
from _shared.ui.status_bar import StatusBar
from _shared.ui.submit_flow import hear_loads
from journal_entries.core.journal_entry.journal_entry import AbsolutePosition
from journal_entries.core.journal_entry.journal_entry_csv import JournalEntryCsv
from journal_entries.core.pens.mock_pen import MockPen
from journal_entries.core.pens.one_pen import OnePen
from journal_entries.core.pens.pen import Pen
from journal_entries.core.walk.walk import Walk
from journal_entries.pages.walk.ui.connect_dialog import ConnectDialog
from journal_entries.pages.walk.ui.journal_entry_card import JournalEntryCard, format_bench_spot_label
from journal_entries.pages.walk.ui.pen_link import link_mock_pen, link_one_pen
from journal_entries.pages.walk.ui.room_panels import RoomPanels
from journal_entries.pages.walk.ui.room_selector import RoomSelector
from journal_entries.pages.walk.ui.walk_complete_dialog import WalkCompleteDialog
from journal_entries.settings import WALKS, get_pen


@ui.page("/journal_entries/{name}")
def draw_walk_page(name: str) -> None:
    """The walk of the name, such as morning. Another name goes back to the home page, a walk whose submission
    loads to its review page: when the page opens, and when a load of the walk starts while it is open, such as from
    another tab."""
    if name not in WALKS:
        ui.navigate.to("/journal_entries")
        return
    draft = JournalEntryCsv(name)
    # a walk submitted as it is on an earlier day removed: a new day's walk starts empty
    start_over_if_submitted_earlier(draft, datetime.now(TIMEZONE).date())
    # its review page shows the load until it ends: the draft is not changed while it is loaded
    if get_running_submission(draft) is not None:
        ui.navigate.to(f"/journal_entries/{name}/review")
        return
    ui.page_title(f"{name.capitalize()} walk")
    review_url = f"/journal_entries/{name}/review"
    hear_loads(draft, LoadListener(on_load_started=lambda _: ui.navigate.to(review_url)))

    # the screen's height, so the cards can fill what the status bar leaves. more scrolls in the room panels
    ui.query(".nicegui-content").classes("h-screen")

    # local to the page. one visitor at a time works on the draft
    walk = Walk(draft)

    def move_room(step: int) -> None:
        """Moves to the room step rooms away: what is typed in every card is kept, so nothing to ask."""
        # drawn again only when the room changed
        if walk.move_room(step):
            show_room()

    def select(position: AbsolutePosition) -> None:
        walk.select(position)
        show_room()

    def move(direction: str) -> None:
        # drawn again only when the selection moved
        if walk.move(direction):
            show_room()

    def press(key: str) -> None:
        """A key by the name the browser gives it, outside the fields and from the ml alike. Any other: nothing.

        - an arrow key: the walk's direction through the cards of the open room
        - page up and down: the step through the rooms, the previous and the next
        - enter and s: confirm and skip the selected entry
        """
        match key:
            case "ArrowLeft":
                move("left")
            case "ArrowRight":
                move("right")
            case "ArrowUp":
                move("up")
            case "ArrowDown":
                move("down")
            case "PageUp":
                move_room(-1)
            case "PageDown":
                move_room(1)
            case "Enter":
                confirm()
            case "s":
                skip()

    def press_by_key(event: events.KeyEventArguments) -> None:
        if event.action.keydown:
            press(event.key.name)

    def confirm() -> None:
        # Confirm and Enter both come here
        # no toast: the card turning green says it
        if walk.is_confirm_allowed():
            walk.confirm(pen.name)
            show_room()
            show_if_complete()

    def skip() -> None:
        # Skip and S both come here
        # - none selected: S outside the fields, the room complete
        # - no toast: the card turning grey says it
        if walk.get_selected_entry() is not None:
            walk.skip()
            show_room()
            show_if_complete()

    async def ask_delete(position: AbsolutePosition) -> None:
        label = format_bench_spot_label(position)
        if await confirm_dialog.ask(f"Delete the readings of {label}?", "Delete", "delete"):
            walk.delete(position)
            show_room()
            ui.notify(f"{label} deleted", type="info")

    def show_room() -> None:
        """The open room of the walk, which a confirm or skip may have changed: its name and its cards, slid
        in when it is another room. Review, which a confirm, skip or delete may have allowed or not."""
        room_selector.set_room(walk.open_room)
        room_panels.show(walk.get_room_index())
        review_button.set_enabled(walk.is_review_allowed())

    def show_if_complete() -> None:
        """The walk complete dialog, after the confirm or skip of the last entry: only an unconfirmed entry is
        confirmed or skipped, so a walk complete after one has just been completed."""
        if walk.is_complete():
            walk_complete_dialog.open()

    def notify_error(message: str) -> None:
        ui.notify(message, type="negative")

    def draw_cards() -> None:
        """The cards of the open room, from the walk, Drip on top, Drain below."""
        # grow: the height the status bar leaves. auto-rows-[1fr]: rows of one height, never under what a card holds
        with ui.grid().classes("w-full grow auto-rows-[1fr] grid-cols-1 sm:grid-cols-2 gap-4"):
            for entry in walk.get_entries(walk.open_room):
                position = entry.get_key()
                card = JournalEntryCard(
                    entry,
                    is_selected=position == walk.selected,
                    live_values=walk.live_values,
                    is_confirm_allowed=walk.is_confirm_allowed,
                    on_select=lambda position=position: select(position),
                    on_confirm=confirm,
                    on_skip=skip,
                    on_delete=lambda position=position: ask_delete(position),
                    on_key=press,
                    on_change=walk.write,
                )
                # selected by a key, a confirm or a delete, it may be out of view, such as on the mother walk
                if position == walk.selected:
                    card.scroll_into_view()

    # the values go to the selected entry
    # the pen the settings dialog sets, read as the page opens
    pen: Pen
    if get_pen() == "mock_pen":
        pen = MockPen(on_live=walk.receive_live_value, on_error=notify_error)
        attach_connect = link_mock_pen(pen)
    else:
        pen = OnePen(on_live=walk.receive_live_value, on_error=notify_error)
        attach_connect = link_one_pen(pen)

    ConnectDialog(pen, attach_connect)

    status_bar = StatusBar()
    with status_bar.left:
        ui.button("Back", icon="arrow_back", on_click=lambda: ui.navigate.to("/journal_entries")).props("flat")
    with status_bar.center:
        room_selector = RoomSelector(walk.open_room, has_room=walk.has_room, on_move=move_room)
    with status_bar.right:
        review_button = ui.button(
            "Review and submit", icon="table_view", on_click=lambda: ui.navigate.to(review_url)
        ).props("flat")
        review_button.set_enabled(walk.is_review_allowed())
        # why it is disabled, shown only then
        with review_button:
            ui.tooltip("All measurements must be taken before reviewing").bind_visibility_from(
                review_button, "enabled", backward=lambda enabled: not enabled
            )

    # the dialogs of the page: a delete, and the walk complete
    confirm_dialog = ConfirmDialog()
    walk_complete_dialog = WalkCompleteDialog(review_url)

    # the keys outside the fields. in the ml the card passes them on, in the remarks none (JournalEntryCard)
    ui.keyboard(on_key=press_by_key)

    room_panels = RoomPanels(draw_cards, walk.get_room_index())
