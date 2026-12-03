-- one row per test run of a load that did not pass: the columns ctl_failures__rows and ctl_failures__load share
-- - a run belongs to a load through the load_id var Airflow passes to dbt
-- - elementary_test_results_id and is_single_row are internal: to join the stored rows, and to split the two views
with
elementary_test_results as (select * from {{ ref("elementary", "elementary_test_results") }}),

test_result_rows as (select * from {{ ref("elementary", "test_result_rows") }}),

dbt_invocations as (select * from {{ ref("elementary", "dbt_invocations") }}),

dbt_tests as (select * from {{ ref("elementary", "dbt_tests") }}),

loads as (select * from {{ source("dw_control", "ctl_loads") }}),

-- each load's latest row, its current state: ctl_loads is append only, one row per state
pick_current_state as (
    select distinct on (loads.load_id)
        loads.load_id,
        loads.dataset,
        loads.state,
        loads.uri,
        loads.recorded_at,
        loads.state_description
    from loads
    -- 1 is load_id, 5 is recorded_at
    order by 1 asc, 5 desc
),

-- the load of the run. compared as text: a load_id var that is not a uuid matches nothing instead of failing the view
assign_load as (
    select
        elementary_test_results.id,
        pick_current_state.load_id,
        pick_current_state.dataset,
        pick_current_state.state,
        pick_current_state.uri,
        pick_current_state.recorded_at,
        pick_current_state.state_description
    from elementary_test_results
    inner join dbt_invocations using (invocation_id)
    inner join
        pick_current_state
        on pick_current_state.load_id::text = dbt_invocations.invocation_vars::jsonb ->> 'load_id'
),

-- the message the user sees: the test's meta.description, as the project has it now
assign_description as (
    select
        elementary_test_results.id,
        dbt_tests.description
    from elementary_test_results
    inner join dbt_tests on elementary_test_results.test_unique_id = dbt_tests.unique_id
),

-- the arguments of the test, stored as text
parse_test_params as (
    select
        elementary_test_results.id,
        elementary_test_results.test_params::jsonb as test_params
    from elementary_test_results
),

-- the columns a model-level test names in a list (unique_columns_in_load_and_silver, dbt_constraints keys), joined
list_test_columns as (
    select
        parse_test_params.id,
        string_agg(test_columns.test_column, ', ') as test_columns
    from parse_test_params
    cross join
        lateral jsonb_array_elements_text(
            coalesce(parse_test_params.test_params -> 'columns', parse_test_params.test_params -> 'column_names')
        ) as test_columns (test_column)
    group by 1
),

-- the column of a column test, or the columns a model-level test names, joined
-- - null for a test that names none: a row count, an expression, the business key
-- - text: elementary's column_name is varchar, and coalesce would keep it
assign_field as (
    select
        elementary_test_results.id,
        coalesce(
            elementary_test_results.column_name::text,
            (parse_test_params.test_params ->> 'column_A') || ', ' || (parse_test_params.test_params ->> 'column_B'),
            list_test_columns.test_columns
        ) as field
    from elementary_test_results
    left join parse_test_params using (id)
    left join list_test_columns using (id)
),

-- text, as every other text column: elementary creates these as varchar
convert_to_text as (
    select
        elementary_test_results.id,
        elementary_test_results.invocation_id::text as invocation_id,
        elementary_test_results.status::text as status,
        elementary_test_results.test_short_name::text as test_short_name,
        elementary_test_results.table_name::text as table_name
    from elementary_test_results
),

-- elementary stores utc without a zone
convert_detected_at as (
    select
        elementary_test_results.id,
        elementary_test_results.detected_at at time zone 'utc' as detected_at
    from elementary_test_results
),

-- single row: the run stored rows that carry a row_id. anything else is a failure of the test as a whole
assign_is_single_row as (
    select
        elementary_test_results.id,
        exists(
            select
            from test_result_rows
            where
                test_result_rows.elementary_test_results_id = elementary_test_results.id
                and test_result_rows.result_row::jsonb ? 'row_id'
        ) as is_single_row
    from elementary_test_results
),

-- everything the run returned, in the order elementary stored it. none for an error or a skip
collect_test_output as (
    select
        elementary_test_results.id,
        jsonb_agg(test_result_rows.result_row::jsonb order by test_result_rows.row_index) as test_output_raw
    from elementary_test_results
    inner join test_result_rows on elementary_test_results.id = test_result_rows.elementary_test_results_id
    group by 1
)

select
    elementary_test_results.id as elementary_test_results_id,
    assign_load.load_id as load_id,
    assign_load.state as load_state,
    assign_load.state_description as load_state_description,
    assign_load.uri as load_uri,
    assign_load.recorded_at as load_recorded_at,
    convert_to_text.invocation_id as test_invocation_id,
    convert_detected_at.detected_at as test_detected_at,
    convert_to_text.status as test_status,
    convert_to_text.test_short_name as test_name,
    assign_description.description as test_description,
    collect_test_output.test_output_raw as test_output_raw,
    assign_load.dataset as dataset,
    -- not a keyword in postgres, only in sqlfluff's list
    convert_to_text.table_name as model,  -- noqa: RF04
    assign_field.field as field,
    assign_is_single_row.is_single_row as is_single_row

from elementary_test_results
-- inner: only the runs of a load. a setup build, refresh_gold or a hand run has no load_id
inner join assign_load using (id)
left join assign_description using (id)
left join assign_field using (id)
left join convert_to_text using (id)
left join convert_detected_at using (id)
left join assign_is_single_row using (id)
left join collect_test_output using (id)
where elementary_test_results.status != 'pass'
