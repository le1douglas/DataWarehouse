"""The grid of the GroSens readings page: the day's draft, one line per flowering room side, the shared grid with what
a cell takes, GroSens' own."""

import re

from _shared.ui.work_in_progress_grid import WorkInProgressGrid
from grosens_readings.core.grosens_readings_csv import DECIMAL_SEPARATOR

# a value as it may be typed: digits 0 to 9 with at most one decimal separator, . or ,, and at least one digit. empty
# too. what staging cannot cast, cast_select makes null, so a pair of them would pass as nothing typed:
# - a separator alone is not a number
# - [0-9], not \d: python's \d matches the digits of every script, such as ３ or ٤, which staging cannot cast
_TYPED_VALUE = re.compile(r"([0-9]+[.,]?[0-9]*|[.,][0-9]+)?")


class ReadingsGrid(WorkInProgressGrid):
    """The shared grid, a cell taking a number only."""

    def validate_cell_input(self, text: str) -> str | None:
        """None for anything but digits 0 to 9 with at most one decimal separator, a separator alone included.

        - a , becomes ., the draft's separator: a Dutch keyboard's number pad types ,
        - nothing else checked, such as a range: staging judges it
        """
        if not _TYPED_VALUE.fullmatch(text):
            return None
        return text.replace(",", DECIMAL_SEPARATOR)
