-- Analisis 2: Kedalaman (depth) dan frekuensi (frequency) diskon per kategori dan platform

SELECT
    p.platform_name,
    f.category,
    COUNT(*) AS total_observations,
    SUM(CASE WHEN f.discount_pct > 0 THEN 1 ELSE 0 END) AS discounted_observations,
    ROUND(
        (SUM(CASE WHEN f.discount_pct > 0 THEN 1 ELSE 0 END)::NUMERIC / NULLIF(COUNT(*), 0)) * 100,
        2
    ) AS discount_frequency_pct,
    ROUND(AVG(f.discount_pct), 2) AS avg_discount_all_pct,
    ROUND(
        AVG(CASE WHEN f.discount_pct > 0 THEN f.discount_pct END),
        2
    ) AS avg_discount_depth_pct,
    MAX(f.discount_pct) AS max_discount_pct,
    ROUND(
        AVG(CASE WHEN f.discount_amount > 0 THEN f.discount_amount END),
        2
    ) AS avg_discount_amount_idr
FROM {{ ref('fct_product_price_daily') }} AS f
INNER JOIN {{ ref('dim_platform') }} AS p
    ON f.platform_id = p.platform_id
GROUP BY p.platform_name, f.category
ORDER BY p.platform_name, f.category
