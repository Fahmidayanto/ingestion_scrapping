-- Panel 4: Indikator Kesegaran Data (Freshness) & Kesehatan Pipeline (strictly gold layer)
SELECT
    pl.platform_name,
    COUNT(*) AS record_count,
    COUNT(DISTINCT f.master_product_id) AS unique_master_products,
    MIN(f.crawled_at) AS first_crawled_at,
    MAX(f.crawled_at) AS last_crawled_at,
    ROUND(
        CAST(EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MAX(f.crawled_at))) / 3600.0 AS NUMERIC),
        2
    ) AS hours_since_last_crawl,
    CASE
        WHEN EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MAX(f.crawled_at))) / 3600.0 <= 24 THEN 'HEALTHY'
        WHEN EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MAX(f.crawled_at))) / 3600.0 <= 72 THEN 'WARNING'
        ELSE 'STALE'
    END AS freshness_status
FROM gold.fct_product_price_daily AS f
INNER JOIN gold.dim_platform AS pl
    ON f.platform_id = pl.platform_id
GROUP BY pl.platform_name
ORDER BY pl.platform_name;
