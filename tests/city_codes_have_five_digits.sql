-- 市区町村コードは数字 5 桁で、先頭 2 桁が都道府県コードと同じ。結果が0行ならテスト成功。
-- 先頭の 0 が落ちたコードは、ほかの表と結合できない

{% set tables = ['mart_trade_prices', 'mart_land_prices', 'mart_appraisal_reports'] %}
{% for table in tables %}
select '{{ table }}' as table_name, city_code, prefecture_code, count(*) as row_count
from {{ ref(table) }}
where
    city_code is not null
    and (not regexp_full_match(city_code, '[0-9]{5}') or city_code[1:2] <> prefecture_code)
group by all
{% if not loop.last %}union all{% endif %}
{% endfor %}
