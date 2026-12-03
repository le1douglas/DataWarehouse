-- the load's first row, landed or refused_at_ingest
insert into dw_control.ctl_loads (load_id, dataset, state, uri, content_hash, state_description)
values (%(load_id)s, %(dataset)s, %(state)s, %(uri)s, %(content_hash)s, %(state_description)s)
