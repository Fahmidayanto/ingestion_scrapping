{{
    config(
        materialized='incremental',
        unique_key='record_id',
        incremental_strategy='merge'
    )
}}

-- Grain: 1 baris per observasi produk unik per platform per tanggal crawl (record_id)
SELECT
    record_id,
    master_product_id,
    platform_id,
    CAST(TO_CHAR(crawl_date, 'YYYYMMDD') AS INTEGER) AS date_key,
    crawl_date,
    category,
    brand,
    is_bundle,
    price,
    original_price,
    discount_amount,
    discount_pct,
    product_name,
    product_url,
    crawled_at
FROM {{ ref('int_products_matched') }}
{% if is_incremental() %}
WHERE crawled_at > (
    SELECT COALESCE(MAX(crawled_at), '1970-01-01'::timestamptz)
    FROM {{ this }}
)
{% endif %}
