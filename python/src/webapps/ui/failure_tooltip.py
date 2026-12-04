"""The tooltip of a cell of the review grid the load of the export failed or warned on: what each test said, what the
file sent and what staging made of it.

- NiceGUI elements in the box of CellTooltip (cell_tooltip.py), a block per failure, a line between two:
  ⚠ and its status in its color, the test's message, then a grid per staging column it names
- the grid: a column per file column the staging column comes from, its name over the text the file sent, then →,
  then the staging column over the value staging judged
- every staging column of a failure, not only the cell's: absolute_position names room, bench and spot together
- a value no text stands for in italics: null, and an empty text as empty. a text "null" upright, as any text
- a whole row's failure: its status and message only, it names no column
"""

from typing import Any

from nicegui import ui

from webapps.warehouse.failures_feedback_field import FailuresFeedbackField
from webapps.warehouse.failures_feedback_row import FailuresFeedbackRow

# the lines of a grid: under its names, and between two file columns. the text's own color, faded, so they show
# on the tooltip's background in light and dark mode
_LINE = "1px solid color-mix(in srgb, currentColor 40%, transparent)"
# the Quasar class of the status line, by status: the grid's highlight colors (review_grid.py), dark enough to read
_STATUS_CLASSES = {"fail": "text-red-8", "warn": "text-orange-9"}


def build_failure_tooltip(failures: list[FailuresFeedbackRow]) -> None:
    """The tooltip of a cell, from every failure on it, in the order given, in the current slot
    (CellTooltip.add_content)."""
    with ui.column().classes("gap-2"):
        for place, failure in enumerate(failures):
            if place:
                ui.separator()
            _build_failure(failure)


def _build_failure(failure: FailuresFeedbackRow) -> None:
    """⚠ and the test's status, its message, then a grid per staging column."""
    with ui.column().classes("gap-1"):
        ui.label(f"⚠ {failure.status}").classes(f"font-medium {_STATUS_CLASSES[failure.status]}")
        ui.label(failure.description)
        for column, field in (failure.fields or {}).items():
            _build_field(column, field)


def _build_field(staging_column: str, field: FailuresFeedbackField) -> None:
    """spot | room → absolute_position over their values. without file columns, the staging column alone."""
    sent = list(field.sent.items())
    # the file columns, →, the staging column
    columns = len(sent) + 2 if sent else 1
    with ui.grid(columns=" ".join(["auto"] * columns)).classes("gap-0 mt-1"):
        # the names
        for place, (file_column, _) in enumerate(sent):
            _build_name(file_column, has_line_right=place < len(sent) - 1)
        if sent:
            ui.label("→").classes("px-2")
        _build_name(staging_column)
        # the values
        for place, (_, text) in enumerate(sent):
            _build_value(text, has_line_right=place < len(sent) - 1)
        if sent:
            ui.label()
        _build_value(field.value)


def _build_name(column: str, *, has_line_right: bool = False) -> None:
    """A column's name in the grid, with the line under it."""
    name = ui.label(column).classes("px-2 font-medium").style(f"border-bottom: {_LINE}")
    if has_line_right:
        name.style(f"border-right: {_LINE}")


def _build_value(value: Any, *, has_line_right: bool = False) -> None:
    """A value of the grid: a text as it is, a number as it is, null and an empty text in italics."""
    if value is None:
        cell = ui.label("null").classes("italic")
    elif value == "":
        cell = ui.label("empty").classes("italic")
    else:
        cell = ui.label(str(value))
    cell.classes("px-2")
    if has_line_right:
        cell.style(f"border-right: {_LINE}")
