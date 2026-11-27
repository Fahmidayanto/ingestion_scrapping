-- Analisis 1: Platform paling murah untuk produk sebanding & Price Index per platform
-- Level 1 (exact_sku): SKU identik (brand + varian + pack_size sama persis di >= 2 platform)
-- Level 2 (brand_category): Produk dengan brand + kategori sama di >= 2 platform (saat pack_size eksklusif per channel, misal 760ml vs 770ml)
-- Price Index = (rata-rata harga platform / rata-rata harga lintas platform) * 100 (< 100 = lebih murah)

WITH exact_sku_avg AS (
    SELECT
        f.master_product_id AS group_key,
        p.platform_name,
        ROUND(AVG(f.price), 2) AS avg_platform_price
    FROM {{ ref('fct_product_price_daily') }} AS f
    INNER JOIN {{ ref('dim_product_master') }} AS d
        ON f.master_product_id = d.master_product_id
    INNER JOIN {{ ref('dim_platform') }} AS p
        ON f.platform_id = p.platform_id
    WHERE d.platform_count >= 2
      AND f.is_bundle = FALSE
    GROUP BY f.master_product_id, p.platform_name
),

exact_indexed AS (
    SELECT
        'exact_sku' AS comparison_level,
        s.platform_name,
        s.group_key,
        s.avg_platform_price,
        ROUND((s.avg_platform_price / NULLIF(AVG(s.avg_platform_price) OVER (PARTITION BY s.group_key), 0)) * 100, 2) AS item_price_index
    FROM exact_sku_avg AS s
),

brand_cat_pairs AS (
    SELECT
        f.brand || '|' || f.category AS group_key
    FROM {{ ref('fct_product_price_daily') }} AS f
    WHERE f.is_bundle = FALSE
    GROUP BY f.brand, f.category
    HAVING COUNT(DISTINCT f.platform_id) >= 2
),

brand_cat_avg AS (
    SELECT
        f.brand || '|' || f.category AS group_key,
        p.platform_name,
        ROUND(AVG(f.price), 2) AS avg_platform_price
    FROM {{ ref('fct_product_price_daily') }} AS f
    INNER JOIN brand_cat_pairs AS bcp
        ON (f.brand || '|' || f.category) = bcp.group_key
    INNER JOIN {{ ref('dim_platform') }} AS p
        ON f.platform_id = p.platform_id
    WHERE f.is_bundle = FALSE
    GROUP BY f.brand, f.category, p.platform_name
),

brand_cat_indexed AS (
    SELECT
        'brand_category' AS comparison_level,
        s.platform_name,
        s.group_key,
        s.avg_platform_price,
        ROUND((s.avg_platform_price / NULLIF(AVG(s.avg_platform_price) OVER (PARTITION BY s.group_key), 0)) * 100, 2) AS item_price_index
    FROM brand_cat_avg AS s
),

combined AS (
    SELECT * FROM exact_indexed
    UNION ALL
    SELECT * FROM brand_cat_indexed
)

SELECT
    comparison_level,
    platform_name,
    COUNT(DISTINCT group_key) AS comparable_groups,
    ROUND(AVG(avg_platform_price), 2) AS avg_comparable_price,
    ROUND(AVG(item_price_index), 2) AS price_index
FROM combined
GROUP BY comparison_level, platform_name
ORDER BY comparison_level, price_index ASC
