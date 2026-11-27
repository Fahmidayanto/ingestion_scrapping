{% snapshot snap_product_master %}

{{
    config(
        target_schema='silver',
        unique_key='master_product_id',
        strategy='check',
        check_cols=['canonical_name', 'category', 'brand', 'pack_size_label', 'is_bundle']
    )
}}

SELECT
    master_product_id,
    canonical_key,
    canonical_name,
    category,
    brand,
    pack_size_label,
    is_bundle
FROM {{ ref('dim_product_master') }}

{% endsnapshot %}
