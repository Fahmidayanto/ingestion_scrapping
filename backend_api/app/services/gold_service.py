from datetime import date

from app.core.db import get_db_cursor


def list_products(
    category: str | None,
    brand: str | None,
    search: str | None,
    limit: int,
    offset: int,
) -> dict:
    clauses = ["1=1"]
    params: list = []

    if category:
        clauses.append("category = %s")
        params.append(category)
    if brand:
        clauses.append("LOWER(brand) = LOWER(%s)")
        params.append(brand)
    if search:
        clauses.append("LOWER(canonical_name) LIKE LOWER(%s)")
        params.append(f"%{search}%")

    where_sql = " AND ".join(clauses)
    with get_db_cursor() as cur:
        cur.execute(f"SELECT COUNT(*) AS cnt FROM gold.dim_product_master WHERE {where_sql}", params)
        total = cur.fetchone()["cnt"]
        cur.execute(
            f"""
            SELECT
                master_product_id, canonical_name, category, brand,
                pack_size_label, is_bundle, platform_count, observation_count
            FROM gold.dim_product_master
            WHERE {where_sql}
            ORDER BY observation_count DESC, canonical_name ASC
            LIMIT %s OFFSET %s
            """,
            params + [limit, offset],
        )
        items = [dict(r) for r in cur.fetchall()]
    return {"total": total, "limit": limit, "offset": offset, "items": items}


def list_prices(
    product_id: str | None,
    platform: str | None,
    category: str | None,
    start_date: date | None,
    end_date: date | None,
    limit: int,
    offset: int,
) -> dict:
    clauses = ["1=1"]
    params: list = []

    if product_id:
        clauses.append("f.master_product_id = %s")
        params.append(product_id)
    if platform:
        clauses.append("LOWER(p.platform_id) = LOWER(%s)")
        params.append(platform)
    if category:
        clauses.append("f.category = %s")
        params.append(category)
    if start_date:
        clauses.append("f.crawl_date >= %s")
        params.append(start_date)
    if end_date:
        clauses.append("f.crawl_date <= %s")
        params.append(end_date)

    where_sql = " AND ".join(clauses)
    base_join = """
        FROM gold.fct_product_price_daily AS f
        INNER JOIN gold.dim_platform AS p ON f.platform_id = p.platform_id
        INNER JOIN gold.dim_product_master AS d ON f.master_product_id = d.master_product_id
    """
    with get_db_cursor() as cur:
        cur.execute(f"SELECT COUNT(*) AS cnt {base_join} WHERE {where_sql}", params)
        total = cur.fetchone()["cnt"]
        cur.execute(
            f"""
            SELECT
                f.record_id, f.master_product_id, d.canonical_name,
                p.platform_name, f.category, f.brand, f.crawl_date,
                f.price, f.original_price, f.discount_pct, f.crawled_at
            {base_join}
            WHERE {where_sql}
            ORDER BY f.crawl_date DESC, f.price ASC
            LIMIT %s OFFSET %s
            """,
            params + [limit, offset],
        )
        items = [dict(r) for r in cur.fetchall()]
    return {"total": total, "limit": limit, "offset": offset, "items": items}


def list_recommendations(
    product_id: str | None,
    recommendation_date: date | None,
    limit: int,
    offset: int,
) -> dict:
    clauses = ["1=1"]
    params: list = []

    if product_id:
        clauses.append("r.master_product_id = %s")
        params.append(product_id)
    if recommendation_date:
        clauses.append("r.recommendation_date = %s")
        params.append(recommendation_date)

    where_sql = " AND ".join(clauses)
    base_join = """
        FROM gold.fct_price_recommendation AS r
        INNER JOIN gold.dim_product_master AS d ON r.master_product_id = d.master_product_id
    """
    with get_db_cursor() as cur:
        cur.execute(f"SELECT COUNT(*) AS cnt {base_join} WHERE {where_sql}", params)
        total = cur.fetchone()["cnt"]
        cur.execute(
            f"""
            SELECT
                r.recommendation_id, r.master_product_id, d.canonical_name,
                d.category, r.recommendation_date, r.competitor_min_price,
                r.competitor_median_price, r.competitor_max_price,
                r.recommended_price, r.model_version, r.generated_at
            {base_join}
            WHERE {where_sql}
            ORDER BY r.recommendation_date DESC, r.recommended_price ASC
            LIMIT %s OFFSET %s
            """,
            params + [limit, offset],
        )
        items = [dict(r) for r in cur.fetchall()]
    return {"total": total, "limit": limit, "offset": offset, "items": items}


def trigger_recommendation_batch(
    discount_below_median_pct: float,
    margin_floor_pct: float,
    model_version: str,
) -> dict:
    median_factor = round(1.0 - (discount_below_median_pct / 100.0), 4)
    floor_factor = round(margin_floor_pct / 100.0, 4)

    with get_db_cursor() as cur:
        cur.execute("SELECT MAX(date_key) AS max_dk, MAX(crawl_date) AS max_dt FROM gold.fct_product_price_daily;")
        latest = cur.fetchone()
        if not latest or not latest["max_dk"]:
            raise ValueError("gold.fct_product_price_daily is empty")

        max_dk = latest["max_dk"]
        max_dt = latest["max_dt"]

        cur.execute(
            "DELETE FROM gold.fct_price_recommendation WHERE date_key = %s AND model_version = %s;",
            [max_dk, model_version],
        )
        cur.execute(
            """
            INSERT INTO gold.fct_price_recommendation (
                recommendation_id, master_product_id, date_key, recommendation_date,
                competitor_platform_count, observation_count, competitor_min_price,
                competitor_median_price, competitor_max_price, recommended_price,
                model_version, generated_at
            )
            SELECT
                MD5(master_product_id || '|' || CAST(date_key AS TEXT) || '|' || %s),
                master_product_id,
                date_key,
                crawl_date,
                COUNT(DISTINCT platform_id),
                COUNT(*),
                MIN(price),
                ROUND(CAST(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY price) AS NUMERIC), 2),
                MAX(price),
                ROUND(
                    GREATEST(
                        CAST(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY price) AS NUMERIC) * %s,
                        MIN(price) * %s
                    ),
                    2
                ),
                %s,
                CURRENT_TIMESTAMP
            FROM gold.fct_product_price_daily
            WHERE date_key = %s
            GROUP BY master_product_id, date_key, crawl_date
            RETURNING generated_at;
            """,
            [model_version, median_factor, floor_factor, model_version, max_dk],
        )
        inserted_rows = cur.fetchall()

    return {
        "status": "completed",
        "model_version": model_version,
        "recommendation_date": max_dt,
        "products_processed": len(inserted_rows),
        "generated_at": inserted_rows[0]["generated_at"],
    }
