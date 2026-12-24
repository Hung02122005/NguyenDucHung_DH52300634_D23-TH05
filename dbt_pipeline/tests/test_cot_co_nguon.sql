-- FR-02: mọi cột của bảng công bố (schema core, audit) đều ghi nguồn trong
-- meta.nguon (bảng.cột bản trích hoặc "cột tính"). Trả về cột còn thiếu nguồn.
{%- set co_nguon = ['__'] -%}
{%- for node in graph.nodes.values()
      if node.resource_type == 'model' and node.config.schema in ['core', 'audit'] -%}
  {%- for col in node.columns.values() -%}
    {%- set meta = col.meta or {} -%}
    {%- set meta2 = (col.config or {}).get('meta', {}) if col.config is mapping else {} -%}
    {%- if meta.get('nguon') or meta2.get('nguon') -%}
      {%- do co_nguon.append(node.config.schema ~ '.' ~ node.name ~ '.' ~ col.name) -%}
    {%- endif -%}
  {%- endfor -%}
{%- endfor %}
select table_schema, table_name, column_name
from information_schema.columns
where table_schema in ('core', 'audit')
  and table_schema || '.' || table_name || '.' || column_name not in (
    {%- for c in co_nguon %}'{{ c }}'{{ ',' if not loop.last }}{% endfor -%}
  )
