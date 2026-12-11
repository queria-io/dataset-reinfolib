{{ config(enabled=(target.name == 'station_points_pilot')) }}

with source_rows as (
    select
        json_extract_string(properties, '$.point_in_time_name_ja') as period,
        json_extract_string(properties, '$.price_information_category_name_ja') as price_category,
        json_extract_string(properties, '$.land_type_name_ja') as property_type,
        json_extract_string(properties, '$.prefecture_name_ja') as prefecture,
        json_extract_string(properties, '$.city_code') as city_code,
        json_extract_string(properties, '$.city_name_ja') as city_and_county,
        json_extract_string(properties, '$.district_name_ja') as district_name,
        json_extract_string(properties, '$.u_transaction_price_total_ja') as trade_price_text,
        json_extract_string(properties, '$.u_area_ja') as area_text,
        st_geomfromgeojson(geometry) as geom
    from {{ source('reinfolib_source', 'trade_price_station_points') }}
),
parsed as (
    select
        *,
        try_cast(regexp_extract(period, '^([0-9]{4})年第[1-4]四半期$', 1) as integer) as year,
        try_cast(regexp_extract(period, '^[0-9]{4}年第([1-4])四半期$', 1) as integer) as quarter,
        replace(translate(trade_price_text, '０１２３４５６７８９，．', '0123456789,.'), ',', '') as ungrouped_price
    from source_rows
)
select
    year,
    quarter,
    price_category,
    property_type,
    prefecture,
    city_code,
    city_and_county,
    district_name,
    case
        when regexp_full_match(ungrouped_price, '[0-9]+([.][0-9]{1,4})?万円')
            then try_cast(
                try_cast(regexp_extract(ungrouped_price, '^([0-9]+[.]?[0-9]*)万円$', 1) as decimal(25, 4)) * 10000
                as bigint
            )
        when regexp_full_match(ungrouped_price, '[0-9]+円')
            then try_cast(regexp_extract(ungrouped_price, '^([0-9]+)円$', 1) as bigint)
    end as trade_price,
    trade_price_text,
    area_text,
    geom
from parsed
where year >= extract(year from current_date) - 1
