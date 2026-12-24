{#-
  Dùng đúng tên schema khai báo (raw, staging, intermediate, core, audit)
  thay vì ghép tiền tố "main_staging"... để nhóm 20 / dashboard đọc
  tên schema cố định như đã công bố (NFR-02).
-#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
