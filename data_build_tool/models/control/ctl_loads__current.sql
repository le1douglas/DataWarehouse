-- one row per load, its latest row in ctl_loads: its current state
-- - ctl_loads is append only, one row per state
-- - read by the load dag (airflow/dags/utils/control/sql) and by ctl_failures
with
loads as (select * from {{ source("dw_control", "ctl_loads") }})

select distinct on (loads.load_id)
    loads.load_id as load_id,
    loads.dataset as dataset,
    loads.state as state,
    loads.state_description as state_description,
    loads.uri as uri,
    loads.content_hash as content_hash,
    loads.recorded_at as recorded_at

from loads
-- the latest row of each load: 1 is load_id, 7 is recorded_at
order by 1 asc, 7 desc
