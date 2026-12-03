-- a row for the new state, only when the load's current state is the one before it, then the load's state
-- - dataset, uri and content_hash: copied from the current row (ctl_loads__current)
-- - appended_rows: 1, or 0 when the load is in another state, or not there
-- - current_state: the new state when appended, else the one before, null when the load is not there
with
latest_state as (
    select
        ctl_loads__current.load_id,
        ctl_loads__current.dataset,
        ctl_loads__current.state,
        ctl_loads__current.uri,
        ctl_loads__current.content_hash
    from dw_control.ctl_loads__current
    where ctl_loads__current.load_id = %(load_id)s
),

append_state as (
    insert into dw_control.ctl_loads (load_id, dataset, state, uri, content_hash, state_description)
    select
        latest_state.load_id,
        latest_state.dataset,
        %(state)s as state,
        latest_state.uri,
        latest_state.content_hash,
        %(state_description)s as state_description
    from latest_state
    where latest_state.state = %(previous_state)s
    returning ctl_loads.state
),

count_appended_rows as (
    select count(*) as appended_rows
    from append_state
)

select
    count_appended_rows.appended_rows,
    coalesce(
        (select append_state.state from append_state),
        (select latest_state.state from latest_state)
    ) as current_state
from count_appended_rows
