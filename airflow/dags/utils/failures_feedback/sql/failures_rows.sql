-- audit's failing rows, one per test and row: report_failures' failures_rows, grouped there per record
-- - audit's tests only, those of stg_<dataset>: publish and restore_keys test silver and gold with the same load_id
-- - by the record's place in the file, then fail before warn
-- - failing_row: the staging row the test judged. source_row: the row as the file sent it
select
    ctl_failures__rows.load_record_number,
    ctl_failures__rows.test_status,
    ctl_failures__rows.test_description,
    ctl_failures__rows.field,
    ctl_failures__rows.failing_row,
    ctl_failures__rows.source_row
from dw_control.ctl_failures__rows
where
    ctl_failures__rows.load_id = %(load_id)s
    and ctl_failures__rows.model = 'stg_' || ctl_failures__rows.dataset
order by
    ctl_failures__rows.load_record_number,
    case ctl_failures__rows.test_status
        when 'fail' then 1
        when 'warn' then 2
    end,
    ctl_failures__rows.test_description
