"""What a load of a file ended with, from its report (load_dataset.load_file), or why there is none: what the review
page shows after a submission."""

from dataclasses import dataclass, field

from webapps.core.warehouse import load_dataset
from webapps.core.warehouse.failures_feedback_load import FailuresFeedbackLoad, read_failures_feedback_load
from webapps.core.warehouse.failures_feedback_row import FailuresFeedbackRow, read_failures_feedback_rows


@dataclass(frozen=True)
class LoadOutcome:
    """A load's end, in words, and its failures.

    - headline: the load's state in words, or why there is no report
    - is_reported: false when there is no report, such as Airflow not reached: headline says why, no failures
    - is_published: the load reached silver and gold
    - replaced_rows: the load's rows that replace a row of silver with the same key
    - failures_load: the failures of the file as a whole
    - failures_rows: the failures of its rows
    """

    headline: str
    is_reported: bool = True
    is_published: bool = False
    replaced_rows: int = 0
    failures_load: list[FailuresFeedbackLoad] = field(default_factory=list)
    failures_rows: list[FailuresFeedbackRow] = field(default_factory=list)


def read_load_outcome(report: dict) -> LoadOutcome:
    """The outcome of a load from its report. A missing key raises: a report not shaped as the spec."""
    # null when dbt broke before any test
    headline = report["state_description"] or f"The load ended {report['state']}: Airflow's log says why"
    return LoadOutcome(
        headline=headline,
        is_published=load_dataset.is_published(report),
        # 0 when missing: the report of a load that ran while Airflow had no replaced_rows yet
        replaced_rows=report.get("replaced_rows", 0),
        failures_load=read_failures_feedback_load(report),
        failures_rows=read_failures_feedback_rows(report),
    )
