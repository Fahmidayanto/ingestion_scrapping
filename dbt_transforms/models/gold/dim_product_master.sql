WITH matched AS (
    SELECT * FROM {{ ref('int_products_matched') }}
),

ranked AS (
    SELECT
        master_product_id,
        canonical_key,
        product_name,
        category,
        brand,
        pack_size_label,
        normalized_size_value,
        normalized_size_unit,
        is_bundle,
        platform_id,
        crawled_at,
        ROW_NUMBER() OVER (
            PARTITION BY master_product_id
            ORDER BY LENGTH(product_name) ASC, crawled_at DESC
        ) AS name_rank
    FROM matched
),

platform_counts AS (
    SELECT
        master_product_id,
        COUNT(DISTINCT platform_id) AS platform_count,
        COUNT(*) AS observation_count
    FROM matched
    GROUP BY master_product_id
)

SELECT
    r.master_product_id,
    r.canonical_key,
    r.product_name AS canonical_name,
    r.category,
    r.brand,
    r.pack_size_label,
    r.normalized_size_value,
    r.normalized_size_unit,
    r.is_bundle,
    pc.platform_count,
    pc.observation_count
FROM ranked AS r
INNER JOIN platform_counts AS pc
    ON r.master_product_id = pc.master_product_id
WHERE r.name_rank = 1
