"""A failure of one row of the file, from a load's report (load_dataset.load_file): what the grid highlights.

- one per test that failed or warned on a record: the report's failures_rows (.scratch/report-failures/spec.md),
  one element per record with its failures inside, flattened, each failure with its record's load_record_number
- in the report's order: by load_record_number, fail before warn within one
"""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FailuresFeedbackRow:
    """A test that failed or warned on one row of the file.

    - load_record_number: the row's place in the file, 1 for the first row after the header
    - status: fail or warn
    - description: the test's message, meta.description
    - bronze_fields: each file column to highlight → the text the file sent. an empty cell is "", never None
    - staging_fields: each staging column the test names → its value as staging judged it, None when it could not be
      cast. absolute_position, from room, bench and spot, is one of them: not a column of the file
    - both None: the test names no column, the whole row is highlighted
    """

    load_record_number: int
    status: str
    description: str
    bronze_fields: dict[str, str] | None
    staging_fields: dict[str, Any] | None

    def is_whole_row(self) -> bool:
        """The test names no column: the whole row is highlighted, not a cell."""
        return self.bronze_fields is None


def read_failures_feedback_rows(report: dict) -> list[FailuresFeedbackRow]:
    """Every failure of a row in the report, one per test and record, in its order. A missing key raises: a report not
    shaped as the spec."""
    return [
        FailuresFeedbackRow(
            load_record_number=record["load_record_number"],
            status=failure["status"],
            description=failure["description"],
            bronze_fields=failure["bronze_fields"],
            staging_fields=failure["staging_fields"],
        )
        for record in report["failures_rows"]
        for failure in record["failures"]
    ]
