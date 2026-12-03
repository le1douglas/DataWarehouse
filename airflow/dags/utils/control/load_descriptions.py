# a load's state in words, state_description in dw_control.ctl_loads, for people
# - imported as utils.control.load_descriptions: the dags folder is on the python path
# - read from what the state's step left: the ctl_failures views, silver and bronze
# - only reads: utils.control.ctl_loads writes the description with its state
import psycopg
from psycopg import sql
from psycopg.rows import dict_row

# the load's dataset: the same on every row of a load
_DATASET = """
select ctl_loads.dataset
from dw_control.ctl_loads
where ctl_loads.load_id = %(load_id)s
limit 1
"""

# the tests of audit that warned, each once
# - audit's tests are those of stg_<dataset>. restore_keys runs with the same load_id, on gold
_DESCRIBE_ACCEPTED = """
with
warned_tests as (
    select
        ctl_failures__rows.test_name,
        ctl_failures__rows.field
    from dw_control.ctl_failures__rows
    where
        ctl_failures__rows.load_id = %(load_id)s
        and ctl_failures__rows.model = 'stg_' || ctl_failures__rows.dataset
        and ctl_failures__rows.test_status = 'warn'
    union
    select
        ctl_failures__load.test_name,
        ctl_failures__load.field
    from dw_control.ctl_failures__load
    where
        ctl_failures__load.load_id = %(load_id)s
        and ctl_failures__load.model = 'stg_' || ctl_failures__load.dataset
        and ctl_failures__load.test_status = 'warn'
)

select count(*) as warnings
from warned_tests
"""

# what audit's failures point at, as ctl_failures__rows and ctl_failures__load show them
# - tests and rows: the failing rows, a test by its name and field
# - file failures: a test of the load as a whole that did not pass, or could not run
# - nothing when neither found one: dbt broke before any test, the reason is in the audit task's log
_DESCRIBE_REFUSED = """
with
count_failing_rows as (
    select
        count(distinct (ctl_failures__rows.test_name, ctl_failures__rows.field)) as tests,
        count(distinct ctl_failures__rows.row_id) as failing_rows
    from dw_control.ctl_failures__rows
    where
        ctl_failures__rows.load_id = %(load_id)s
        and ctl_failures__rows.model = 'stg_' || ctl_failures__rows.dataset
        and ctl_failures__rows.test_status = 'fail'
),

count_file_failures as (
    select count(*) as file_failures
    from dw_control.ctl_failures__load
    where
        ctl_failures__load.load_id = %(load_id)s
        and ctl_failures__load.model = 'stg_' || ctl_failures__load.dataset
        and ctl_failures__load.test_status != 'warn'
)

select
    count_failing_rows.tests,
    count_failing_rows.failing_rows,
    count_file_failures.file_failures
from count_failing_rows
cross join count_file_failures
where count_failing_rows.tests + count_file_failures.file_failures > 0
"""

# the load's rows in silver, and those that replaced a row with the same unique_key
# - silver has no load_id: its rows are the load's by row_id, which bronze ties to the load
# - counted in silver, not bronze: staging may one day combine or drop rows
# - replaced: warn_overwritten_rows, a test of audit, which compares the load with silver before publish
_DESCRIBE_PUBLISHED = """
with
count_published_rows as (
    select count(*) as published_rows
    from dw_silver.{silver}
    inner join dw_bronze.brnz_load_metadata_columns using (row_id)
    where brnz_load_metadata_columns.load_id = %(load_id)s
),

count_replaced_rows as (
    select count(distinct ctl_failures__rows.row_id) as replaced_rows
    from dw_control.ctl_failures__rows
    where
        ctl_failures__rows.load_id = %(load_id)s
        and ctl_failures__rows.test_name = 'warn_overwritten_rows'
)

select
    count_published_rows.published_rows,
    count_replaced_rows.replaced_rows
from count_published_rows
cross join count_replaced_rows
"""

# each state's description: a query of what its step left, and the words it fills
# - failed has no query: what broke is in the publish task's log
_DESCRIPTIONS = {
    "accepted": (_DESCRIBE_ACCEPTED, "Passed the data tests, {warnings} warnings"),
    "refused": (_DESCRIBE_REFUSED, "{tests} data tests failed on {failing_rows} rows, {file_failures} file failures"),
    "published": (
        _DESCRIBE_PUBLISHED,
        "{published_rows} rows published to silver, {replaced_rows} replaced older ones",
    ),
    "failed": (None, "Publishing failed: check silver before sending the file again"),
}


def describe(connection: psycopg.Connection, load_id: str, state: str) -> str | None:
    # the state in words, from what its step left in the ctl_failures views, silver and bronze
    # - none when the query finds nothing, or the load is not there
    # - in a savepoint: a query that breaks leaves no description, never an unwritten state
    query, words = _DESCRIPTIONS[state]
    if query is None:
        return words
    try:
        with connection.transaction():
            found = connection.execute(_DATASET, {"load_id": load_id}).fetchone()
            if found is None:
                return None
            silver = sql.Identifier(f"slvr_{found[0]}")
            composed = sql.SQL(query).format(silver=silver)
            found = connection.cursor(row_factory=dict_row).execute(composed, {"load_id": load_id}).fetchone()
    except psycopg.Error as error:
        print(f"load {load_id}: no description for {state}: {error}")
        return None
    if found is None or None in found.values():
        return None
    return words.format(**found)
