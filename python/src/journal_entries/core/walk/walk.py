"""The walk through the rooms, such as the morning walk: no UI, so it is tested without a browser."""

from journal_entries.core.journal_entry.journal_entry import AbsolutePosition, JournalEntry
from journal_entries.core.journal_entry.journal_entry_csv import JournalEntryCsv
from journal_entries.settings import WalkSettings, get_always_allow_review

# the step of each direction through the open room, by the grid of two columns: left and right in walk order, up
# and down in the same column. one column, on a narrow screen, is not followed: a keyboard means a wide one
DIRECTION_STEPS = {"left": -1, "right": 1, "up": -2, "down": 2}


def is_review_allowed(journal: JournalEntryCsv) -> bool:
    """The walk of the csv may be reviewed, and so submitted: once it is complete, but always with always allow review
    set."""
    return get_always_allow_review() or journal.is_complete()


class Walk:
    """The journal entries of the walk, the open room, the selected entry, and every read and write of the csv.

    - entries: one per absolute position, in walk order: rooms in their order, in each every spot of a bench, then
      the next bench (WalkSettings). the csv is the only record of a confirmed one: read again each time, never kept.
      each confirm, skip and delete writes its own row
    - what it keeps is the page's, lost with it: the unconfirmed entries the page has shown (_unconfirmed), with the
      ml and remarks typed in them, in any room, and the pen's live values of the selected one. no copy of the csv:
      an unconfirmed row holds its key only
    - a room is the entries with its name: there is no room object
    - open_room: the name of the room shown and worked on, set only by go_to_room
    - selected: the absolute position of the entry being measured, or None. set only by select: an unconfirmed
      entry of the open room
    - the pen is not its own: the page passes its values and its name
    """

    def __init__(self, settings: WalkSettings, journal: JournalEntryCsv) -> None:
        self.rooms = settings.rooms
        self.journal = journal
        # by absolute position: made from its row the first time it is read, dropped once it is confirmed
        self._unconfirmed: dict[AbsolutePosition, JournalEntry] = {}
        self.open_room = ""
        self.selected: AbsolutePosition | None = None
        # the first room of the list, for now
        self.go_to_room(self.rooms[0])

    def get_entries(self, room: str) -> list[JournalEntry]:
        """The entries of the room, in walk order, the csv read again: a confirmed one the csv's, an unconfirmed one
        the page's, with what is typed in it."""
        return [entry for entry in self._read_entries().values() if entry.room == room]

    def get_selected_entry(self) -> JournalEntry | None:
        """The selected entry, unconfirmed: the page's, so the csv is not read for each live value."""
        return None if self.selected is None else self._unconfirmed.get(self.selected)

    def select(self, position: AbsolutePosition | None) -> None:
        """Selects the entry at the position, or none. The only place the selection is set.

        - an entry must be unconfirmed and of the open room: a confirmed one is only deleted
        - the entry deselected, when unconfirmed, loses its live values: only the selected entry holds the pen's
        """
        if position is not None and not self._is_selectable(self._read_entries()[position]):
            raise ValueError(f"{position} is confirmed or not in room {self.open_room}")
        deselected = self.get_selected_entry()
        if position != self.selected and deselected is not None:
            deselected.clear_live_values()
        self.selected = position

    def move(self, direction: str) -> bool:
        """Selects the nearest selectable entry in the direction from the selected one, as a tap would. True when
        the selection moved: none there, or nothing selected, and nothing changes.
        - left and right go round the room: past the last entry, the first
        - up and down stop at its edge: going round would change column"""
        if self.selected is None:
            return False
        step = DIRECTION_STEPS[direction]
        position = self._find_selectable(self._get_selected_index(), step, wrap=abs(step) == 1)
        if position is None:
            return False
        self.select(position)
        return True

    def go_to_room(self, name: str) -> None:
        """Opens the room and selects its first unconfirmed entry, none when it is complete. What is typed in its
        entries, and in those of every other room, is kept."""
        self.open_room = name
        self.select(self._find_selectable(-1, 1, wrap=False))

    def has_room(self, step: int) -> bool:
        """There is a room step rooms from the open one: -1 the one before, 1 the next. The rooms stop at the
        first and the last."""
        return 0 <= self.get_room_index() + step < len(self.rooms)

    def move_room(self, step: int) -> bool:
        """Opens the room step rooms from the open one, as go_to_room. True when it moved: none there, and nothing
        changes."""
        if not self.has_room(step):
            return False
        self.go_to_room(self.rooms[self.get_room_index() + step])
        return True

    def is_complete(self) -> bool:
        """Every entry of every room is confirmed: no row of the csv in_progress. What is typed is not."""
        return self.journal.is_complete()

    def is_review_allowed(self) -> bool:
        return is_review_allowed(self.journal)

    def get_room_index(self) -> int:
        """The place of the open room in the walk, 0 for the first."""
        return self.rooms.index(self.open_room)

    def receive_live_value(self, metric: str, value: float | None) -> None:
        """A live value of the pen, for the selected entry. Dropped when none is selected."""
        entry = self.get_selected_entry()
        if entry is not None:
            entry.receive_live_value(metric, value)

    def is_confirm_allowed(self) -> bool:
        """The selected entry is ready."""
        entry = self.get_selected_entry()
        return entry is not None and entry.is_ready()

    def confirm(self, device: str) -> None:
        """Confirms the selected entry as taken by the device, then selects the next."""
        entry = self.get_selected_entry()
        if entry is None or not entry.is_ready():
            raise ValueError("the selected entry is not ready to be confirmed")
        self._write(entry.make_confirmed(device))
        self._select_next()

    def skip(self) -> None:
        """Confirms the selected entry as skipped: no pen needed, its remarks kept. Then selects the next."""
        entry = self.get_selected_entry()
        if entry is None:
            raise ValueError("no entry is selected")
        self._write(entry.make_skipped())
        self._select_next()

    def delete(self, position: AbsolutePosition) -> None:
        """Empties the confirmed entry at the position, of the open room, and selects it."""
        entry = self._read_entries()[position]
        if not entry.is_confirmed():
            raise ValueError(f"{position} is not confirmed")
        room, bench, spot = position
        self._write(JournalEntry(spot, room=room, bench=bench))
        self.select(position)

    def read_csv_text(self) -> str:
        """The csv as it is on disk, every room."""
        return self.journal.read_text()

    def _read_entries(self) -> dict[AbsolutePosition, JournalEntry]:
        """Every entry of the walk, by absolute position, in walk order, the csv read again.

        - confirmed: the csv's. a kept unconfirmed one of its position, confirmed since, such as in another tab, is
          dropped: the csv wins
        - unconfirmed: the page's, made from its row the first time it is read
        """
        entries = self.journal.read_entries()
        for position, entry in entries.items():
            if entry.is_confirmed():
                self._unconfirmed.pop(position, None)
            else:
                entries[position] = self._unconfirmed.setdefault(position, entry)
        return entries

    def _write(self, entry: JournalEntry) -> None:
        """Writes the entry to its row of the csv, then drops the page's unconfirmed entry of its position: a
        confirmed one is the csv's, a deleted one made again from its row at the next read. A write that fails
        keeps it, with what is typed."""
        self.journal.write_entry(entry)
        self._unconfirmed.pop(entry.get_absolute_position(), None)

    def _select_next(self) -> None:
        """The next unconfirmed entry of the open room after the one just confirmed, round the room as the right
        arrow goes. When it is complete, the next room is opened, the last room excepted: nothing selected then."""
        position = self._find_selectable(self._get_selected_index(), 1, wrap=True)
        if position is None and self.move_room(1):
            return
        self.select(position)

    def _get_selected_index(self) -> int:
        """The place of the selected entry in the open room, 0 for the first. Only called with one selected."""
        positions = [entry.get_absolute_position() for entry in self.get_entries(self.open_room)]
        return positions.index(self.selected)

    def _is_selectable(self, entry: JournalEntry) -> bool:
        """Unconfirmed and of the open room: a confirmed entry is only deleted."""
        return not entry.is_confirmed() and entry.room == self.open_room

    def _find_selectable(self, start: int, step: int, wrap: bool) -> AbsolutePosition | None:
        """The first selectable entry of the open room after the index start, stepping by step in walk order: 1
        the next, -1 the one before, 2 the next in the same column of two. Every search of the selection.
        - start -1, step 1, no wrap: the first selectable entry of the room
        - wrap: round the room, past the last entry the first, the start itself left out
        - no wrap: stops at the edge of the room
        None when there is none."""
        entries = self.get_entries(self.open_room)
        if wrap:
            indexes = [(start + step * offset) % len(entries) for offset in range(1, len(entries))]
        else:
            end = len(entries) if step > 0 else -1
            indexes = list(range(start + step, end, step))
        ahead = (entries[i] for i in indexes)
        return next((entry.get_absolute_position() for entry in ahead if self._is_selectable(entry)), None)
