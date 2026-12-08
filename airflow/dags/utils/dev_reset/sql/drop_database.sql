-- the warehouse dropped: dev only (the dag reset_database)
-- - with (force): every connection to it is closed first
-- - database: filled with psycopg.sql, an identifier
drop database if exists {database} with (force)
