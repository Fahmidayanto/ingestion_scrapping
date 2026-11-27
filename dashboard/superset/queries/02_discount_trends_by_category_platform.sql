-- Panel 2: Tren & Kedalaman Diskon berdasarkan Tanggal, Kategori, dan Platform (strictly gold layer)
SELECT
    d.full_date AS crawl_date,
    d.day_name,
    pl.platform_name,
    f.category,
    COUNT(*) AS total_observations,
    COUNT(*) FILTER (WHERE f.discount_pct > 0) AS discounted_observations,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE f.discount_pct > 0) / NULLIF(COUNT(*), 0),
        2
    ) AS discount_frequency_pct,
    ROUND(
        COALESCE(AVG(f.discount_pct) FILTER (WHERE f.discount_pct > 0), 0),
        2
    ) AS avg_discount_depth_pct,
    ROUND(MAX(f.discount_pct), 2) AS max_discount_pct
FROM gold.fct_product_price_daily AS f
INNER JOIN gold.dim_platform AS pl
    ON f.platform_id = pl.platform_id
INNER JOIN gold.dim_date AS d
    ON f.date_key = d.date_key
GROUP BY
    d.full_date,
    d.day_name,
    pl.platform_name,
    f.category
ORDER BY
    d.full_date DESC,
    pl.platform_name,
    f.category;
