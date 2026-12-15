-- every row of a reference model of dw_silver, every column, for a webapp to read as it starts
-- - {reference}: the model, such as ref_rooms, filled with psycopg.sql.Identifier
-- - no order: a table keeps none, the webapp orders by a column of its own, such as walk_order
-- - every column, whatever the model: one query for every ref_ model (noqa AM04)
select *  -- noqa: AM04
from dw_silver.{reference}
