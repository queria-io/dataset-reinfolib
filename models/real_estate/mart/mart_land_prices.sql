{# dbt は一時テーブルに書いてから改名するため、書き込み中だけスキーマの設定を変える。
   並列書き込みで離れた地点が同じ行グループに入らないようにする。 #}
{{ config(
    materialized='table',
    pre_hook=[
        "SET threads = 1",
        "CALL reinfolib.set_option('parquet_row_group_size', 32768, schema => 'real_estate')",
    ],
    post_hook=[
        "CALL reinfolib.set_option('parquet_row_group_size', 122880, schema => 'real_estate')",
        "RESET threads",
    ],
) }}

{# 地域メッシュの順 (1 次メッシュ → 2 次メッシュ) に並べて書き出す。
   商圏分析は地点の周り数 km を緯度経度で引くので、並んでいれば Parquet の行グループ統計で
   数ブロックに絞れる。並んでいないと 1995 年からの全国の地点を読み切ることになり、
   ブラウザの初回で数分かかる。年は同じ場所の中で並べる #}
select * from {{ ref('stg_land_prices') }}
order by
    floor(latitude * 1.5),
    floor(longitude),
    floor(latitude * 12),
    floor(longitude * 8),
    point_id,
    year
