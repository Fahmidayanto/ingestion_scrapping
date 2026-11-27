WITH latest_date AS (
    SELECT MAX(date_key) AS max_date_key
    FROM {{ ref('fct_product_price_daily') }}
),

competitor_stats AS (
    SELECT
        f.master_product_id,
        f.date_key,
        f.crawl_date,
        COUNT(DISTINCT f.platform_id) AS competitor_platform_count,
        COUNT(*) AS observation_count,
        ROUND(CAST(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.price) AS NUMERIC), 2) AS competitor_median_price,
        MIN(f.price) AS competitor_min_price,
        MAX(f.price) AS competitor_max_price
    FROM {{ ref('fct_product_price_daily') }} AS f
    INNER JOIN latest_date AS ld
        ON f.date_key = ld.max_date_key
    GROUP BY f.master_product_id, f.date_key, f.crawl_date
)

SELECT
    MD5(master_product_id || '|' || CAST(date_key AS TEXT) || '|rule_v1.0') AS recommendation_id,
    master_product_id,
    date_key,
    crawl_date AS recommendation_date,
    competitor_platform_count,
    observation_count,
    competitor_min_price,
    competitor_median_price,
    competitor_max_price,
    -- Rule batch v1.0: target 3% di bawah median kompetitor, dibatasi margin floor 95% dari min kompetitor
    ROUND(
        GREATEST(
            competitor_median_price * 0.97,
            competitor_min_price * 0.95
        ),
        2
    ) AS recommended_price,
    'rule_median_minus_3pct_floor_95pct_min_v1.0' AS model_version,
    CURRENT_TIMESTAMP AS generated_at
FROM competitor_stats
