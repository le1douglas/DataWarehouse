-- one row per failing row of a test run: which row and its place in the file, which field, the value staging judged
-- and the text of the file
-- - only the runs whose stored rows carry a row_id (is_single_row): ctl_failures__load has the others
-- - failing_value and source_value are null when field names more than one column, or none
{#
    the bronze tables: every table that inherits the load metadata columns, read when the model is compiled
    - a new dataset is in at the next build, nothing to add here
    - not source(): dbt reads a model's sources when it parses, before any query, so the bronze tables are not in
      this model's lineage (dbt docs, OpenMetadata)
    - empty while dbt parses
    TODO dbt_utils.get_relations_by_pattern once the database name is lowercase (docs/REMINDERS.md)
#}
{%- set bronze_tables = [] %}
{%- if execute %}
    {%- set bronze_tables = run_query(
        "select inhrelid::regclass::text from pg_inherits"
        ~ " where inhparent = 'dw_bronze.brnz_load_metadata_columns'::regclass order by 1"
    ).columns[0].values() %}
{%- endif %}

with
failures as (select * from {{ ref("ctl_failures") }}),

test_result_rows as (select * from {{ ref("elementary", "test_result_rows") }}),

-- every bronze table's rows, through their parent: load_record_number for any dataset, with no select per dataset
load_metadata_columns as (select * from {{ source("dw_bronze", "brnz_load_metadata_columns") }}),

-- the rows elementary stored for each single row run, one per failing row
list_failing_rows as (
    select
        failures.elementary_test_results_id,
        test_result_rows.result_row::jsonb as failing_row,
        (test_result_rows.result_row::jsonb ->> 'row_id')::uuid as row_id
    from failures
    inner join test_result_rows using (elementary_test_results_id)
    where failures.is_single_row
),

-- the line of the file each row came from, without the load metadata columns: one select per bronze table
-- - the var prints as a python list, ['row_id', ...], which after array is also a postgres array
collect_source_rows as (
    {%- for bronze_table in bronze_tables %}
        select
            bronze_row.row_id,
            to_jsonb(bronze_row) - array{{ var("load_metadata_columns") }} as source_row
        from {{ bronze_table }} as bronze_row
        {%- if not loop.last %}
            union all
        {%- endif %}
    {%- endfor %}
),

-- the value of the field: as staging judged it, and as the file sent it
-- - source_value is null for a field bronze does not have, such as absolute_position
assign_values as (
    select
        list_failing_rows.elementary_test_results_id,
        list_failing_rows.row_id,
        list_failing_rows.failing_row ->> failures.field as failing_value,
        collect_source_rows.source_row ->> failures.field as source_value
    from list_failing_rows
    inner join failures using (elementary_test_results_id)
    left join collect_source_rows using (row_id)
)

select
    failures.load_id as load_id,
    failures.load_state as load_state,
    failures.load_state_description as load_state_description,
    failures.load_uri as load_uri,
    failures.load_recorded_at as load_recorded_at,
    failures.test_invocation_id as test_invocation_id,
    failures.test_detected_at as test_detected_at,
    failures.test_status as test_status,
    failures.test_name as test_name,
    failures.test_description as test_description,
    failures.test_output_raw as test_output_raw,
    failures.dataset as dataset,
    -- not a keyword in postgres, only in sqlfluff's list
    failures.model as model,  -- noqa: RF04
    failures.field as field,
    list_failing_rows.row_id as row_id,
    load_metadata_columns.load_record_number as load_record_number,
    assign_values.failing_value as failing_value,
    assign_values.source_value as source_value,
    list_failing_rows.failing_row as failing_row,
    collect_source_rows.source_row as source_row

from list_failing_rows
inner join failures using (elementary_test_results_id)
left join collect_source_rows using (row_id)
left join load_metadata_columns using (row_id)
left join assign_values using (elementary_test_results_id, row_id)
-- the latest first: 7 is test_detected_at
order by 7 desc
