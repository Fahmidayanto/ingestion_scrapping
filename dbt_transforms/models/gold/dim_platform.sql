SELECT
    platform_id,
    MAX(platform_name) AS platform_name,
    CASE
        WHEN platform_id = 'klikindomaret' THEN 'e_grocery_retailer'
        WHEN platform_id = 'tokopedia' THEN 'marketplace'
        ELSE 'other'
    END AS channel_type,
    CASE
        WHEN platform_id = 'klikindomaret' THEN 'https://www.klikindomaret.com'
        WHEN platform_id = 'tokopedia' THEN 'https://www.tokopedia.com'
        ELSE NULL
    END AS base_url
FROM {{ ref('int_products_matched') }}
GROUP BY platform_id
