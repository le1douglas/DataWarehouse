-- every load forgotten, so any file can be loaded again: dev only (the dag clear_loads)
-- - ctl_loads: the sha256 of each file sent before, which ingest refuses the same file for
-- - silver: the published rows, which the same rows sent again would replace, with a warning
-- - not bronze, append only, nor elementary's tables: the ctl_failures views read only the loads in ctl_loads
-- - not gold: the next publish rebuilds it from silver
-- - a new dataset adds its silver table
truncate dw_control.ctl_loads, dw_silver.slvr_journal_entries, dw_silver.slvr_plants_batches
