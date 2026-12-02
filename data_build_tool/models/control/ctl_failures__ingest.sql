-- one row per file ingest refused (airflow/dags/utils/ingest_csv.py): a duplicate, not parsable, a header that does
-- not match bronze
-- - no dbt build saw it, so not on ctl_failures: the reason is in ctl_loads, written by ingest
-- - the load columns have the names they have in ctl_failures__rows and ctl_failures__load
with
loads as (select * from {{ source("dw_control", "ctl_loads") }}),

-- the state before each row of a load, null for its first row
assign_previous_state as (
    select
        loads.load_id,
        loads.state,
        lag(loads.state) over (partition by loads.load_id order by loads.recorded_at) as previous_state
    from loads
)

select
    loads.load_id as load_id,
    loads.state as load_state,
    loads.uri as load_uri,
    loads.recorded_at as load_recorded_at,
    loads.dataset as dataset,
    loads.refusal_reason as refusal_reason

from loads
inner join assign_previous_state using (load_id, state)
-- refused as the load's first state: ingest never landed it. an audit's refusal follows landed
where
    assign_previous_state.state = 'refused'
    and assign_previous_state.previous_state is null
-- the latest first: 4 is load_recorded_at
order by 4 desc
