WITH source_data AS (
    SELECT
        record_id,
        platform,
        kategori,
        nama_produk,
        price,
        original_price,
        discount,
        detail_produk,
        url,
        source_url,
        crawler_version,
        payload_hash,
        crawled_at,
        ROW_NUMBER() OVER (
            PARTITION BY record_id
            ORDER BY crawled_at DESC
        ) AS row_num
    FROM {{ source('raw', 'klikindomaret_products') }}
),

deduped AS (
    SELECT *
    FROM source_data
    WHERE row_num = 1
),

parsed AS (
    SELECT
        record_id,
        'klikindomaret' AS platform_id,
        platform AS platform_name,
        TRIM(kategori) AS category,
        TRIM(REGEXP_REPLACE(REPLACE(nama_produk, CHR(160), ' '), '\s+', ' ', 'g')) AS product_name,
        CAST(price AS NUMERIC(12, 2)) AS price,
        CAST(GREATEST(original_price, price) AS NUMERIC(12, 2)) AS original_price,
        CAST(
            GREATEST(original_price, price) - price
            AS NUMERIC(12, 2)
        ) AS discount_amount,
        CASE
            WHEN GREATEST(original_price, price) > 0 THEN
                ROUND(
                    ((GREATEST(original_price, price) - price) / GREATEST(original_price, price)) * 100,
                    2
                )
            ELSE 0.00
        END AS discount_pct,
        NULLIF(TRIM(detail_produk), '') AS product_detail,
        url AS product_url,
        source_url,
        crawler_version,
        payload_hash,
        crawled_at,
        CAST(crawled_at AT TIME ZONE 'Asia/Jakarta' AS DATE) AS crawl_date,
        (
            LOWER(nama_produk) ~ '(twinpack|multipack|karton|dus|renceng|isi\s*\d+|buy\s*\d+|\d+\s*x\s*\d+)'
        ) AS is_bundle,
        COALESCE(
            REGEXP_MATCH(LOWER(REPLACE(nama_produk, CHR(160), ' ')), '(\d+(?:\.\d+)?)\s*(kg|gram|grm|gr|g|liter|ltr|l|ml|watt|w|cm|mm)\y'),
            REGEXP_MATCH(LOWER(REPLACE(nama_produk, CHR(160), ' ')), '(\d+(?:\.\d+)?)\s*(pcs|sachet|saset|sheets?|lembar|lbr|''s|s)\y')
        ) AS size_match
    FROM deduped
)

SELECT
    record_id,
    platform_id,
    platform_name,
    category,
    product_name,
    price,
    original_price,
    discount_amount,
    discount_pct,
    product_detail,
    product_url,
    source_url,
    crawler_version,
    payload_hash,
    crawled_at,
    crawl_date,
    is_bundle,
    CASE
        WHEN size_match[1] IS NULL THEN NULL
        WHEN size_match[2] IN ('kg') THEN ROUND(CAST(size_match[1] AS NUMERIC) * 1000, 2)
        WHEN size_match[2] IN ('l', 'ltr', 'liter') THEN ROUND(CAST(size_match[1] AS NUMERIC) * 1000, 2)
        ELSE ROUND(CAST(size_match[1] AS NUMERIC), 2)
    END AS normalized_size_value,
    CASE
        WHEN size_match[2] IN ('kg', 'gram', 'grm', 'gr', 'g') THEN 'g'
        WHEN size_match[2] IN ('l', 'ltr', 'liter', 'ml') THEN 'ml'
        WHEN size_match[2] IN ('watt', 'w') THEN 'watt'
        WHEN size_match[2] IN ('cm') THEN 'cm'
        WHEN size_match[2] IN ('mm') THEN 'mm'
        WHEN size_match[2] IN ('sheet', 'sheets', 'lembar', 'lbr') THEN 'sheet'
        WHEN size_match[2] IN ('''s', 's')
            AND LOWER(product_name) ~ '(tisu|tissue|wipes|kapas|cotton|pad)'
            AND LOWER(product_name) !~ 'toilet' THEN 'sheet'
        WHEN size_match[2] IN ('pcs', 'sachet', 'saset', '''s', 's') THEN 'pcs'
        ELSE 'unknown'
    END AS normalized_size_unit
FROM parsed
