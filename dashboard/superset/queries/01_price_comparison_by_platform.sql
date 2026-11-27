-- Panel 1: Perbandingan Harga Produk antar Platform (strictly gold layer)
SELECT
    p.category,
    p.brand,
    p.canonical_name,
    p.pack_size_label,
    pl.platform_name,
    COUNT(*) AS observation_count,
    ROUND(AVG(f.price), 2) AS avg_price_idr,
    ROUND(
        CAST(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.price) AS NUMERIC),
        2
    ) AS median_price_idr,
    MIN(f.price) AS min_price_idr,
    MAX(f.price) AS max_price_idr,
    MAX(f.crawl_date) AS latest_crawl_date
FROM gold.fct_product_price_daily AS f
INNER JOIN gold.dim_product_master AS p
    ON f.master_product_id = p.master_product_id
INNER JOIN gold.dim_platform AS pl
    ON f.platform_id = pl.platform_id
WHERE f.is_bundle = FALSE
GROUP BY
    p.category,
    p.brand,
    p.canonical_name,
    p.pack_size_label,
    pl.platform_name
ORDER BY
    p.category,
    p.brand,
    avg_price_idr ASC;
