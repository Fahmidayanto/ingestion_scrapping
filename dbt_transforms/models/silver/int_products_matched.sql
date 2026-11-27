WITH unified AS (
    SELECT * FROM {{ ref('stg_klikindomaret_products') }}
    UNION ALL
    SELECT * FROM {{ ref('stg_tokopedia_products') }}
),

brand_seed AS (
    SELECT
        LOWER(TRIM(raw_brand_alias)) AS alias_key,
        LOWER(TRIM(canonical_brand)) AS canonical_brand
    FROM {{ ref('product_mapping_seed') }}
),

brand_matched AS (
    SELECT
        u.*,
        COALESCE(
            (
                SELECT bs.canonical_brand
                FROM brand_seed AS bs
                WHERE POSITION(bs.alias_key IN LOWER(u.product_name)) > 0
                ORDER BY LENGTH(bs.alias_key) DESC
                LIMIT 1
            ),
            NULLIF(
                SPLIT_PART(
                    TRIM(
                        REGEXP_REPLACE(
                            LOWER(TRIM(REGEXP_REPLACE(u.product_name, '[^a-zA-Z0-9\s]', ' ', 'g'))),
                            '^(?:\d+\s*(?:pcs|biji|pack|buah|botol|box|dus|lsn|sachet|x)?\s+|(?:paket|promo|gratis|free|beli|buy|new|isi)\s+)+',
                            ''
                        )
                    ),
                    ' ',
                    1
                ),
                ''
            ),
            'unknown'
        ) AS brand
    FROM unified AS u
),

canonicalized AS (
    SELECT
        *,
        CASE
            WHEN normalized_size_value IS NOT NULL THEN
                TRIM(TO_CHAR(normalized_size_value, 'FM999999990.##')) || normalized_size_unit
            ELSE 'unparsed'
        END AS pack_size_label,
        REGEXP_REPLACE(
            TRIM(
                REGEXP_REPLACE(
                    REGEXP_REPLACE(
                        LOWER(product_name),
                        '\[[^\]]*\]|\([^\)]*\)|promo|baru|murah|gratis|free|beli|buy|refill|pouch|botol|twinpack|multipack|karton|dus|renceng|\d+(?:\.\d+)?\s*(kg|gram|grm|gr|g|liter|ltr|l|ml|watt|w|cm|mm|pcs|sachet|saset|sheets?|lembar|lbr|''s|s)\y',
                        ' ',
                        'g'
                    ),
                    '[^a-z0-9\s]',
                    ' ',
                    'g'
                )
            ),
            '\s+',
            ' ',
            'g'
        ) AS core_tokens
    FROM brand_matched
),

keyed AS (
    SELECT
        *,
        brand
            || '|'
            || COALESCE(NULLIF(ARRAY_TO_STRING((STRING_TO_ARRAY(core_tokens, ' '))[1:3], ' '), ''), 'generic')
            || '|'
            || pack_size_label
            || '|'
            || CASE WHEN is_bundle THEN 'bundle' ELSE 'single' END
        AS canonical_key
    FROM canonicalized
)

SELECT
    MD5(canonical_key) AS master_product_id,
    canonical_key,
    brand,
    pack_size_label,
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
    normalized_size_value,
    normalized_size_unit
FROM keyed
