-- Panel 3: Rekomendasi Harga vs Harga Kompetitor Saat Ini (strictly gold layer)
WITH latest_run AS (
    SELECT
        MAX(recommendation_date) AS max_rec_date,
        MAX(generated_at) AS max_generated_at
    FROM gold.fct_price_recommendation
)
SELECT
    r.recommendation_date,
    p.category,
    p.brand,
    p.canonical_name,
    p.pack_size_label,
    r.competitor_min_price AS competitor_min_idr,
    r.competitor_median_price AS competitor_median_idr,
    r.competitor_max_price AS competitor_max_idr,
    r.recommended_price AS recommended_price_idr,
    ROUND(
        100.0 * (r.recommended_price - r.competitor_median_price)
        / NULLIF(r.competitor_median_price, 0),
        2
    ) AS delta_vs_median_pct,
    CASE
        WHEN r.recommended_price <= r.competitor_min_price * 0.9501 THEN 'AT_MARGIN_FLOOR'
        ELSE 'UNDERCUT_MEDIAN_3PCT'
    END AS pricing_rule_applied,
    r.model_version,
    r.generated_at
FROM gold.fct_price_recommendation AS r
INNER JOIN gold.dim_product_master AS p
    ON r.master_product_id = p.master_product_id
INNER JOIN latest_run AS lr
    ON r.recommendation_date = lr.max_rec_date
    AND r.generated_at = lr.max_generated_at
ORDER BY
    p.category,
    r.competitor_median_price DESC;
