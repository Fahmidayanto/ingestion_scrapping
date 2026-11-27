WITH distinct_dates AS (
    SELECT DISTINCT crawl_date AS full_date
    FROM {{ ref('int_products_matched') }}
)

SELECT
    CAST(TO_CHAR(full_date, 'YYYYMMDD') AS INTEGER) AS date_key,
    full_date,
    EXTRACT(ISODOW FROM full_date)::INTEGER AS day_of_week,
    TRIM(TO_CHAR(full_date, 'Day')) AS day_name,
    EXTRACT(ISODOW FROM full_date) IN (6, 7) AS is_weekend,
    EXTRACT(WEEK FROM full_date)::INTEGER AS week_of_year,
    EXTRACT(MONTH FROM full_date)::INTEGER AS month_num,
    EXTRACT(YEAR FROM full_date)::INTEGER AS year_num
FROM distinct_dates
