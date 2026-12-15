"""A staging column a failure of a row names, from a load's report (load_dataset.read_report): what staging judged, and
what the file sent it as.

- one per key of a row failure's fields (.scratch/report-failures/spec.md), in failures_feedback_row.py
"""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FailuresFeedbackField:
    """A staging column of one record, such as absolute_position, and the file's cells it comes from.

    - value: as staging judged it, after the cast. None when staging holds null: empty, n.a, or not castable
    - sent: each file column it comes from → the text the file sent, such as room, bench and spot for
      absolute_position. an empty cell is "", never None. empty for a column made from no file column
    """

    value: Any
    sent: dict[str, str]
