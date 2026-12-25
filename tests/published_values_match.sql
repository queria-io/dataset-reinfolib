-- 表の値が、国土交通省が公表した地価公示の値と一致することを検証する。結果が0行ならテスト成功。
--
-- 1 行が 1 つの公表値。source_url はその値が載っているページ、expected は公表値、
-- actual は表から同じ条件で読んだ値。値が違う行と、表に行が無い (actual が NULL) 行を返す。
-- 公表値を足すときは、公表元で値を確かめてから行を足す。

WITH published (label, source_url, expected, actual) AS (
    VALUES
    (
        '地価公示 2024年の最高価格（円/m2、東京都中央区銀座4丁目）',
        'https://www.reinfolib.mlit.go.jp/',
        55700000,
        (SELECT max(current_price) FROM {{ ref('mart_land_prices') }}
            WHERE year = 2024 AND land_price_type = 0)
    ),
    (
        '地価公示 2025年の最高価格（円/m2、東京都中央区銀座4丁目）',
        'https://www.reinfolib.mlit.go.jp/',
        60500000,
        (SELECT max(current_price) FROM {{ ref('mart_land_prices') }}
            WHERE year = 2025 AND land_price_type = 0)
    )
)

SELECT label, source_url, expected, actual
FROM published
WHERE actual IS DISTINCT FROM expected
