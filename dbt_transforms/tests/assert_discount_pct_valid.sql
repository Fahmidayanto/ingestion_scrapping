-- Custom test 2: persentase diskon wajib berada pada rentang 0 sampai 100
SELECT
    record_id,
    discount_pct
FROM {{ ref('fct_product_price_daily') }}
WHERE discount_pct < 0 OR discount_pct > 100
