{{ config(alias='trade_price_station_points', enabled=(target.name == 'station_points_pilot')) }}

select * from {{ ref('stg_trade_price_station_points') }}
