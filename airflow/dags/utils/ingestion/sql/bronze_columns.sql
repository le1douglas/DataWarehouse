-- the columns of a bronze table
select columns.column_name
from information_schema.columns
where
    columns.table_schema = 'dw_bronze'
    and columns.table_name = %(table_name)s
