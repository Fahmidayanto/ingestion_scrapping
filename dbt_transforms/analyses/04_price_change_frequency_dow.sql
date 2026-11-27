-- Analisis 4: Frekuensi perubahan harga & pola berdasarkan hari dalam seminggu (day of week)

WITH daily_sku_price AS (
    SELECT
        f.master_product_id,
        f.platform_id,
        f.date_key,
        dt.full_date,
        dt.day_of_week,
        dt.day_name,
        ROUND(AVG(f.price), 2) AS daily_avg_price
    FROM {{ ref('fct_product_price_daily') }} AS f
    INNER JOIN {{ ref('dim_date') }} AS dt
        ON f.date_key = dt.date_key
    GROUP BY
        f.master_product_id,
        f.platform_id,
        f.date_key,
        dt.full_date,
        dt.day_of_week,
        dt.day_name
),

with_prev AS (
    SELECT
        *,
        LAG(daily_avg_price) OVER (
            PARTITION BY master_product_id, platform_id
            ORDER BY full_date
        ) AS prev_day_price
    FROM daily_sku_price
)

SELECT
    day_of_week,
    day_name,
    COUNT(DISTINCT full_date) AS observed_days,
    COUNT(*) AS sku_platform_day_rows,
    SUM(CASE WHEN prev_day_price IS NOT NULL THEN 1 ELSE 0 END) AS comparable_day_pairs,
    SUM(CASE WHEN prev_day_price IS NOT NULL AND daily_avg_price <> prev_day_price THEN 1 ELSE 0 END) AS price_change_events,
    ROUND(
        (
            SUM(CASE WHEN prev_day_price IS NOT NULL AND daily_avg_price <> prev_day_price THEN 1 ELSE 0 END)::NUMERIC
            / NULLIF(SUM(CASE WHEN prev_day_price IS NOT NULL THEN 1 ELSE 0 END), 0)
        ) * 100,
        2
    ) AS price_change_rate_pct
FROM with_prev
GROUP BY day_of_week, day_name
ORDER BY day_of_week
