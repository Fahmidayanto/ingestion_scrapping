-- Custom test 3: harga aktif tidak boleh lebih besar dari harga coret/asli
SELECT
    record_id,
    price,
    original_price
FROM {{ ref('fct_product_price_daily') }}
WHERE price > original_price
