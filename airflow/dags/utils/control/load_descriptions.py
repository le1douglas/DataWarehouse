# a load's state in words, state_description in dw_control.ctl_loads, for people
# - imported as utils.control.load_descriptions: the dags folder is on the python path
# - read from what audit's tests left: the ctl_failures views
# - only reads: utils.control.ctl_loads writes the description with its state
import psycopg
from psycopg.rows import dict_row

from utils.database import read_query

# the queries, in sql/ next to this file
_AUDIT_RESULTS = read_query(__file__, "audit_results")

# each state's description: a query of what its step left, and the words it fills
# - published: what audit found, silver takes staging's rows unchanged
# - failed has no query: what broke is in the publish task's log
_DESCRIPTIONS = {
    "accepted": (_AUDIT_RESULTS, "Passed the data tests, {warnings} warnings"),
    "refused": (_AUDIT_RESULTS, "{tests} data tests failed on {failing_rows} rows, {file_failures} file failures"),
    "published": (_AUDIT_RESULTS, "Load published to silver, {replaced_rows} replaced older ones"),
    "failed": (None, "Publishing failed: check silver before sending the file again"),
}


def describe(connection: psycopg.Connection, load_id: str, state: str) -> str | None:
    # the state in words, from what audit's tests left in the ctl_failures views
    # - none when the query finds nothing
    # - in a savepoint: a query that breaks leaves no description, never an unwritten state
    query, words = _DESCRIPTIONS[state]
    if query is None:
        return words
    try:
        with connection.transaction():
            found = connection.cursor(row_factory=dict_row).execute(query, {"load_id": load_id}).fetchone()
    except psycopg.Error as error:
        print(f"load {load_id}: no description for {state}: {error}")
        return None
    if found is None or None in found.values():
        return None
    # refused, yet no test failed: dbt broke before any test, the reason is in the audit task's log
    if state == "refused" and found["tests"] + found["file_failures"] == 0:
        return None
    return words.format(**found)
