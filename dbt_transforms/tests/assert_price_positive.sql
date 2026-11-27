-- Custom test 1: semua harga aktif dan rekomendasi harga wajib > 0
SELECT
    record_id,
    price
FROM {{ ref('fct_product_price_daily') }}
WHERE price <= 0
