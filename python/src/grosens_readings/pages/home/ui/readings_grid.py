"""The grid of the GroSens readings page: the day's draft, one line per flowering room side, each value edited in
place, and the failures of the load of its submission highlighted."""

from nicegui import events, ui

from _shared.core.warehouse.failures_feedback_cell import read_failures_feedback_cells, read_whole_row_statuses
from _shared.core.warehouse.failures_feedback_row import FailuresFeedbackRow
from _shared.ui.failure_tooltip import FailureTooltip
from grosens_readings.core.grosens_readings_csv import GrosensReadingsCsv, read_typed_value

# the Quasar classes of a failure, by its status: a cell's stronger than a whole row's
_CELL_CLASSES = {"fail": "bg-red-3", "warn": "bg-orange-2"}
_ROW_CLASSES = {"fail": "bg-red-1", "warn": "bg-orange-1"}


class ReadingsGrid(ui.aggrid):
    """One line per row of the draft, in its order, every column of the csv in its order, every value as text.

    - not sorted, columns not moved: the draft's order
    - the values edited, the other columns greyed out
    - each edit written to the draft at once, its row shown again as written: its reading_status and date_time set
      by the draft. nothing checked, staging judges it, but a cell takes only what
      read_typed_value makes a value of: a , becomes ., anything else puts the cell back as it was
    - the draft read when the page is drawn, and again when failures are shown: a change made in another tab shows
      then, or on a reload
    - the failures of a load: each cell its test names highlighted, or the whole row when it names none, each cell's
      failures in its tooltip (FailureTooltip). AG Grid's context holds them, by row id, read by cellClass,
      getRowClass and FailureTooltip
    """

    def __init__(self, draft: GrosensReadingsCsv) -> None:
        self._draft = draft
        self._tooltip = FailureTooltip()
        super().__init__(
            {
                "columnDefs": [_define_column(column) for column in GrosensReadingsCsv.get_columns()],
                "rowData": draft.read_rows(),
                # the key of the row: GrosensReadingsCsv.get_key in JavaScript, joined (_get_row_id)
                ":getRowId": "params => [params.data.room, params.data.room_side].join('|')",
                "defaultColDef": {
                    "sortable": False,
                    # every column in the width, sharing it
                    "flex": 1,
                    ":cellClass": "params => params.context.cellClasses[params.node.id]?.[params.colDef.field]",
                },
                ":getRowClass": "params => params.context.rowClasses[params.node.id]",
                "context": _make_context({}, {}, {}),
                **self._tooltip.grid_handlers(),
                "stopEditingWhenCellsLoseFocus": True,
                "suppressMovableColumns": True,
            }
        )
        self.on("cellValueChanged", self._write_value)

    def show_failures(self, failures: list[FailuresFeedbackRow]) -> None:
        """Highlights the failures of the load of the submission, the ones before gone, the grid drawn again from the
        draft. None: every highlight gone.

        - which cell and which row shows which failures, in which status: FailuresFeedbackCell's
        - the submission is the draft copied: a failure's load_record_number is its row in the draft, 1 for the first
        - cells with the same failures share one tooltip: its key, their place among the tooltips
        """
        rows = self._draft.read_rows()

        def get_row_id(load_record_number: int) -> str:
            return _get_row_id(rows[load_record_number - 1])

        row_classes = {
            get_row_id(number): _ROW_CLASSES[status] for number, status in read_whole_row_statuses(failures).items()
        }
        cell_classes: dict[str, dict[str, str]] = {}
        tooltip_keys: dict[str, dict[str, str]] = {}
        tooltips: list[list[FailuresFeedbackRow]] = []
        for cell in read_failures_feedback_cells(failures, GrosensReadingsCsv.get_columns()):
            row_id = get_row_id(cell.load_record_number)
            if cell.status is not None:
                cell_classes.setdefault(row_id, {})[cell.column] = _CELL_CLASSES[cell.status]
            if cell.failures not in tooltips:
                tooltips.append(cell.failures)
            tooltip_keys.setdefault(row_id, {})[cell.column] = str(tooltips.index(cell.failures))
        self._tooltip.clear_contents()
        for key, tooltip_failures in enumerate(tooltips):
            self._tooltip.add_failures(str(key), tooltip_failures)
        self.options["rowData"] = rows
        self.options["context"] = _make_context(cell_classes, row_classes, tooltip_keys)
        self.update()

    def _write_value(self, event: events.GenericEventArguments) -> None:
        """Writes the value typed to its row of the draft, as read_typed_value makes it, then shows the row as
        written.

        - a cell emptied is an empty string
        - not a value: the cell put back as it was, nothing written
        - a value read_typed_value changes, such as 2,5: the cell set to it, which writes it, as a change of its own
        """
        row = event.args["data"]
        column = event.args["colId"]
        typed = "" if event.args["newValue"] is None else str(event.args["newValue"])
        value = read_typed_value(typed)
        if value != typed:
            previous = "" if event.args["oldValue"] is None else str(event.args["oldValue"])
            self.run_row_method(_get_row_id(row), "setDataValue", column, previous if value is None else value)
            return
        try:
            written = self._draft.update_value(GrosensReadingsCsv.get_key(row), column, value)
        except (OSError, ValueError) as error:
            ui.notify(f"Not written: {error}", type="negative")
            return
        # setData, not setDataValue: no cellValueChanged, so not written again
        self.run_row_method(_get_row_id(written), "setData", written)


def _get_row_id(row: dict[str, str]) -> str:
    """The row's id in the grid: getRowId in Python."""
    return "|".join(GrosensReadingsCsv.get_key(row))


def _make_context(
    cell_classes: dict[str, dict[str, str]], row_classes: dict[str, str], tooltip_keys: dict[str, dict[str, str]]
) -> dict:
    """AG Grid's context, the failures highlighted, by row id: each cell's class, each whole row's, the key of each
    cell's tooltip in the FailureTooltip. Empty: none."""
    return {"cellClasses": cell_classes, "rowClasses": row_classes, "tooltipKeys": tooltip_keys}


def _define_column(column: str) -> dict:
    """The column of the grid, under the csv's name, not AG Grid's capitalized one: edited when it is in
    EDITABLE_COLUMNS, greyed out when not."""
    if column in GrosensReadingsCsv.EDITABLE_COLUMNS:
        return {"field": column, "headerName": column, "editable": True}
    return {"field": column, "headerName": column, "editable": False, "cellStyle": {"opacity": "0.5"}}
