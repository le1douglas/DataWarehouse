-- one row per file ingest refused (airflow/dags/utils/ingest_csv.py): a duplicate, not parsable, a header that does
-- not match bronze
-- - no dbt build saw it, so not on ctl_failures: the reason is in ctl_loads, written by ingest
-- - the load columns have the names they have in ctl_failures__rows and ctl_failures__load
with
loads as (select * from {{ source("dw_control", "ctl_loads") }})

select
    loads.load_id as load_id,
    loads.state as load_state,
    loads.uri as load_uri,
    loads.updated_at as load_updated_at,
    loads.dataset as dataset,
    loads.refusal_reason as refusal_reason

from loads
-- the reason is written only by ingest, with refused: an audit's refusal has none
where loads.refusal_reason is not null
-- the latest first: 4 is load_updated_at
order by 4 desc
