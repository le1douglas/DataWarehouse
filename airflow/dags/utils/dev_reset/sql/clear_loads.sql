-- every load forgotten, so any file can be loaded again: dev only (the dag clear_loads)
-- - ctl_loads: the sha256 of each file sent before, which ingest refuses the same file for
-- - silver: the published rows, which the same rows sent again would replace, with a warning
-- - not bronze, append only, nor elementary's tables: the ctl_failures views read only the loads in ctl_loads
-- - not gold: the next publish rebuilds it from silver
-- silver's tables found here, one truncate with ctl_loads: a new dataset's silver table is in with nothing to add
-- - every table of dw_silver: the datasets' are tables, the ref_ seeds views
-- - a do block: truncate takes its tables as written, not from a query
do $$
declare
    silver_tables text;
begin
    select string_agg(quote_ident(tables.schemaname) || '.' || quote_ident(tables.tablename), ', ')
    into silver_tables
    from pg_tables as tables
    where tables.schemaname = 'dw_silver';
    -- concat_ws skips a null: no silver table yet truncates ctl_loads alone
    execute 'truncate ' || concat_ws(', ', 'dw_control.ctl_loads', silver_tables);
end
$$
