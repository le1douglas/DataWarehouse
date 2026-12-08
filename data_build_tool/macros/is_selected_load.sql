{#
    the where condition of staging: the rows of the load airflow names, --vars '{load_id: <uuid>}' (load_dataset.py)
    - without the var, no row: parse, docs and the setup build need no load, and leave staging empty
    - use: where {{ is_selected_load() }}
#}
{% macro is_selected_load() %}
    {%- set load_id = var("load_id", none) -%}
    {%- if load_id -%} load_id = '{{ load_id }}'::uuid {%- else -%} false {%- endif -%}
{% endmacro %}
