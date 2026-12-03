"""The grid of the review page: every row of the walk's csv, each value edited in place, and the failures of the
load of its export highlighted."""

from nicegui import events, ui

from webapps.state.journal_entry_csv import CSV_COLUMNS, EDITABLE_COLUMNS, JournalEntryCsv, get_row_absolute_position
from webapps.warehouse.failures_feedback_row import FailuresFeedbackRow

# the Quasar classes of a failure, by its status: a cell's stronger than a whole row's
_CELL_CLASSES = {"fail": "bg-red-3", "warn": "bg-orange-2"}
_ROW_CLASSES = {"fail": "bg-red-1", "warn": "bg-orange-1"}


class ReviewGrid(ui.aggrid):
    """One line per row of the csv, its columns in the csv's order, every value as text.

    - each edit is written to the csv at once, as it is typed: nothing is checked, staging judges it
    - only the EDITABLE_COLUMNS edited, the others greyed out
    - the csv read when the page is drawn, and again when failures are shown: a change made to it elsewhere shows
      then, or on a reload
    - the failures of a load: each cell its test names highlighted, or the whole row when it names none, the tests'
      messages as the cells' tooltips. AG Grid's context holds them, by row id, read by cellClass, getRowClass and
      tooltipValueGetter
    """

    def __init__(self, journal: JournalEntryCsv) -> None:
        self._journal = journal
        super().__init__(
            {
                "columnDefs": [_define_column(column) for column in CSV_COLUMNS],
                "rowData": journal.read_rows(),
                # the key of the row: get_row_absolute_position in JavaScript, joined (_get_row_id)
                ":getRowId": "params => [params.data.room, params.data.bench, params.data.spot].join('|')",
                "defaultColDef": {
                    ":cellClass": "params => params.context.cellClasses[params.node.id]?.[params.colDef.field]",
                    ":tooltipValueGetter": "params => params.context.tooltips[params.node.id]?.[params.colDef.field]",
                },
                ":getRowClass": "params => params.context.rowClasses[params.node.id]",
                "context": _make_context({}, {}, {}),
                "tooltipShowDelay": 300,
                "stopEditingWhenCellsLoseFocus": True,
                # the columns stay in the csv's order
                "suppressMovableColumns": True,
            }
        )
        self.on("cellValueChanged", self._write_value)

    def empty(self) -> None:
        """No row left: the csv has just been emptied."""
        self.options["rowData"] = []
        self.options["context"] = _make_context({}, {}, {})
        self.update()

    def show_failures(self, failures: list[FailuresFeedbackRow]) -> None:
        """Highlights the failures of the load of the export, the ones before gone, the grid drawn again from the csv.

        - the export is the csv copied: a failure's load_record_number is its row in the csv, 1 for the first
        - a cell or a row with several: fail wins over warn, the first given wins otherwise, every message in its
          tooltip. a whole row's messages are in every cell's tooltip
        - drawn again from the csv, not from rowData: the grid's rowData is the csv as the page was drawn, without
          the edits since
        """
        rows = self._journal.read_rows()
        cell_classes: dict[str, dict[str, str]] = {}
        row_classes: dict[str, str] = {}
        messages: dict[str, dict[str, list[str]]] = {}
        # fail first, so a cell's or a row's first class is a fail's when it has one
        for failure in sorted(failures, key=lambda failure: failure.status != "fail"):
            row_id = _get_row_id(rows[failure.load_record_number - 1])
            if failure.is_whole_row():
                columns = CSV_COLUMNS
                row_classes.setdefault(row_id, _ROW_CLASSES[failure.status])
            else:
                columns = tuple(failure.bronze_fields)
                for column in columns:
                    cell_classes.setdefault(row_id, {}).setdefault(column, _CELL_CLASSES[failure.status])
            for column in columns:
                messages.setdefault(row_id, {}).setdefault(column, []).append(failure.description)
        tooltips = {
            row_id: {column: "; ".join(texts) for column, texts in row_messages.items()}
            for row_id, row_messages in messages.items()
        }
        self.options["rowData"] = rows
        self.options["context"] = _make_context(cell_classes, row_classes, tooltips)
        self.update()

    def _write_value(self, event: events.GenericEventArguments) -> None:
        """Writes the value edited to its row of the csv. A cell emptied is an empty string."""
        row = event.args["data"]
        value = event.args["newValue"]
        try:
            self._journal.update_value(
                get_row_absolute_position(row), event.args["colId"], "" if value is None else str(value)
            )
        except (OSError, ValueError) as error:
            ui.notify(f"Not written: {error}", type="negative")


def _get_row_id(row: dict[str, str]) -> str:
    """The row's id in the grid: getRowId in Python."""
    return "|".join(get_row_absolute_position(row))


def _make_context(
    cell_classes: dict[str, dict[str, str]], row_classes: dict[str, str], tooltips: dict[str, dict[str, str]]
) -> dict:
    """AG Grid's context, the failures highlighted, by row id: each cell's class, each whole row's, each cell's
    tooltip. Empty: none."""
    return {"cellClasses": cell_classes, "rowClasses": row_classes, "tooltips": tooltips}


def _define_column(column: str) -> dict:
    """The column of the grid: edited when it is in EDITABLE_COLUMNS, greyed out when not."""
    if column in EDITABLE_COLUMNS:
        return {"field": column, "editable": True}
    return {"field": column, "editable": False, "cellStyle": {"opacity": "0.5"}}
