"""One tooltip box for every cell of a grid, next to the pointer (cell_tooltip.vue): its content any NiceGUI elements.

- a tooltip per key, built in Python: with tooltip.add_content(key): ui.label(...)
- the grid names each cell's key in its context, tooltipKeys: {row id: {column: key}}. a cell without one shows none
- several cells can name the same key: their tooltip is built once
- every tooltip is in the page from the start: the browser only switches between them, no round trip on hover
"""

from nicegui import ui
from nicegui.slot import Slot


class CellTooltip(ui.element, component="cell_tooltip.vue"):
    """The box, empty until add_content. A grid shows it through grid_handlers."""

    def grid_handlers(self) -> dict:
        """The grid's options that show the hovered cell's tooltip.

        - getElement: NiceGUI's, the Vue component of this element in the browser
        """
        return {
            ":onCellMouseOver": f"params => getElement({self.id}).show(params)",
            ":onCellMouseOut": f"params => getElement({self.id}).hide()",
        }

    def add_content(self, key: str) -> Slot:
        """The slot of the tooltip of key, to fill with elements: a named slot of the box."""
        return self.add_slot(key)

    def clear_contents(self) -> None:
        """Every tooltip gone, its elements and its slot."""
        self.clear()
        self.slots = {"default": self.default_slot}
        self.update()
