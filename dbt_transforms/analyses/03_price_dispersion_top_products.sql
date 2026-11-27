-- Analisis 3: Produk dengan disparitas/sebaran harga (price dispersion) terbesar
-- Mencakup sebaran lintas platform (platform_count >= 2) serta sebaran antar penjual pada SKU master yang sama

WITH sku_stats AS (
    SELECT
        d.master_product_id,
        d.canonical_name,
        d.category,
        d.brand,
        d.pack_size_label,
        d.platform_count,
        COUNT(*) AS observation_count,
        MIN(f.price) AS min_price,
        MAX(f.price) AS max_price,
        ROUND(AVG(f.price), 2) AS avg_price,
        (MAX(f.price) - MIN(f.price)) AS price_spread_idr,
        ROUND(
            ((MAX(f.price) - MIN(f.price)) / NULLIF(MIN(f.price), 0)) * 100,
            2
        ) AS price_spread_pct,
        ROUND(COALESCE(STDDEV_POP(f.price), 0)::NUMERIC, 2) AS price_stddev_idr
    FROM {{ ref('fct_product_price_daily') }} AS f
    INNER JOIN {{ ref('dim_product_master') }} AS d
        ON f.master_product_id = d.master_product_id
    WHERE f.is_bundle = FALSE
    GROUP BY
        d.master_product_id,
        d.canonical_name,
        d.category,
        d.brand,
        d.pack_size_label,
        d.platform_count
    HAVING COUNT(*) >= 2
       AND MAX(f.price) > MIN(f.price)
)

SELECT
    CASE WHEN platform_count >= 2 THEN 'cross_platform' ELSE 'intra_platform' END AS dispersion_scope,
    canonical_name,
    category,
    brand,
    pack_size_label,
    platform_count,
    observation_count,
    min_price,
    max_price,
    avg_price,
    price_spread_idr,
    price_spread_pct,
    price_stddev_idr
FROM sku_stats
ORDER BY
    platform_count DESC,
    price_spread_pct DESC,
    price_spread_idr DESC
LIMIT 15
