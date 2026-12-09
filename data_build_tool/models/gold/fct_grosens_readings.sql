-- one row per room side per day with at least one value, keyed by its business key
-- - silver is already at this grain: an empty row, kept there so it replaces the side's earlier row, is dropped here
-- - local_date only, not date_time: the day is what the readers want
-- - precision reduced: the values to 2 decimals
with
grosens_readings as (select * from {{ ref("slvr_grosens_readings") }}),

-- the rows with at least one value
filter_typed_rows as (
    select grosens_readings.row_id
    from grosens_readings
    where
        coalesce(
            grosens_readings.ec_min,
            grosens_readings.ec_max,
            grosens_readings.wc_min,
            grosens_readings.wc_max
        ) is not null
),

assign_values as (
    select
        grosens_readings.row_id,
        grosens_readings.ec_min::numeric(4, 2) as ec_min,
        grosens_readings.ec_max::numeric(4, 2) as ec_max,
        grosens_readings.wc_min::numeric(4, 2) as wc_min,
        grosens_readings.wc_max::numeric(4, 2) as wc_max
    from grosens_readings
)


select
    filter_typed_rows.row_id,
    grosens_readings.local_date,
    grosens_readings.room,
    grosens_readings.room_side,
    assign_values.ec_min,
    assign_values.ec_max,
    assign_values.wc_min,
    assign_values.wc_max

from filter_typed_rows
inner join grosens_readings using (row_id)
left join assign_values using (row_id)
