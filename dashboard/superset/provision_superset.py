"""Reproducible Apache Superset provisioning script via Superset REST API.

Creates:
1. PostgreSQL connection to `bfi_finance` (strictly `gold` schema)
2. 4 virtual SQL datasets from `dashboard/superset/queries/*.sql`
3. 7 perceptually honest, CVD-safe charts (KPIs, grouped bars starting at 0, tables)
4. Published 3-row 12-column dashboard: "BFI Competitor Price Analytics"
"""

from __future__ import annotations

import json
import os
import uuid
from http.cookiejar import CookieJar
from pathlib import Path
from urllib import error, parse, request

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def _load_dotenv() -> None:
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

SUPERSET_URL = os.getenv("SUPERSET_URL", f"http://localhost:{os.getenv('SUPERSET_PORT', '8088')}").rstrip("/")
SUPERSET_USER = os.getenv("SUPERSET_ADMIN_USER", "admin")
SUPERSET_PASSWORD = os.getenv("SUPERSET_ADMIN_PASSWORD", "admin")

PG_USER = os.getenv("POSTGRES_USER", "dbt_user")
PG_PASSWORD = os.getenv("POSTGRES_PASSWORD", "changeme_local_dev")
PG_HOST = os.getenv("SUPERSET_TARGET_PG_HOST", "postgres")
PG_PORT = os.getenv("SUPERSET_TARGET_PG_PORT", "5432")
PG_DB = os.getenv("POSTGRES_DB", "bfi_finance")

QUERIES_DIR = Path(__file__).resolve().parent / "queries"
DATASETS = [
    ("gold_price_comparison_by_platform", "01_price_comparison_by_platform.sql"),
    ("gold_discount_trends", "02_discount_trends_by_category_platform.sql"),
    ("gold_recommendation_vs_competitor", "03_recommendation_vs_competitor_price.sql"),
    ("gold_pipeline_freshness_health", "04_pipeline_freshness_health.sql"),
]

# Colorblind-safe categorical palette (Tableau-inspired blue/orange/teal)
CVD_SAFE_SCHEME = "supersetColors"


class SupersetClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url
        self.opener = request.build_opener(request.HTTPCookieProcessor(CookieJar()))
        self.token: str | None = None
        self.csrf: str | None = None

    def call(self, method: str, path: str, payload: dict | None = None) -> dict:
        headers = {"Content-Type": "application/json", "Referer": self.base_url}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if self.csrf:
            headers["X-CSRFToken"] = self.csrf
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = request.Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=30) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {exc.code} on {method} {path}: {body[:300]}") from exc

    def login(self, username: str, password: str) -> None:
        res = self.call(
            "POST",
            "/api/v1/security/login",
            {"username": username, "password": password, "provider": "db", "refresh": True},
        )
        self.token = res["access_token"]
        self.csrf = self.call("GET", "/api/v1/security/csrf_token/").get("result")


def _sql_metric(expr: str, label: str) -> dict:
    return {
        "expressionType": "SQL",
        "sqlExpression": expr,
        "label": label,
        "optionName": f"metric_{uuid.uuid4().hex[:8]}",
    }


def _chart_specs(ds_ids: dict[str, int]) -> list[dict]:
    """Return 7 perceptually honest charts mapped to gold virtual datasets."""
    return [
        # Row 1 (KPIs + Freshness)
        {
            "slice_name": "Total Price Observations (Gold)",
            "viz_type": "big_number_total",
            "datasource_id": ds_ids["gold_pipeline_freshness_health"],
            "row": 1,
            "width": 3,
            "height": 26,
            "params": {
                "viz_type": "big_number_total",
                "metric": _sql_metric("SUM(record_count)", "Total Observations"),
                "y_axis_format": ",d",
                "header_font_size": 0.4,
                "subheader_font_size": 0.15,
                "subheader": "Active Gold Records (Klik Indomaret + Tokopedia)",
            },
        },
        {
            "slice_name": "Total Canonical Master SKUs",
            "viz_type": "big_number_total",
            "datasource_id": ds_ids["gold_pipeline_freshness_health"],
            "row": 1,
            "width": 3,
            "height": 26,
            "params": {
                "viz_type": "big_number_total",
                "metric": _sql_metric("SUM(unique_master_products)", "Master SKUs"),
                "y_axis_format": ",d",
                "header_font_size": 0.4,
                "subheader_font_size": 0.15,
                "subheader": "Matched Products in dim_product_master",
            },
        },
        {
            "slice_name": "Pipeline Freshness & Platform Health",
            "viz_type": "table",
            "datasource_id": ds_ids["gold_pipeline_freshness_health"],
            "row": 1,
            "width": 6,
            "height": 26,
            "params": {
                "viz_type": "table",
                "query_mode": "raw",
                "all_columns": [
                    "platform_name",
                    "record_count",
                    "last_crawled_at",
                    "hours_since_last_crawl",
                    "freshness_status",
                ],
                "order_by_cols": [],
                "row_limit": 20,
                "show_cell_bars": False,
                "table_timestamp_format": "smart_date",
                "include_search": False,
            },
        },
        # Row 2 (Price Comparison + Discount Depth & Frequency)
        {
            "slice_name": "Median Price Comparison by Category & Platform (IDR, Non-Bundle)",
            "viz_type": "echarts_timeseries_bar",
            "datasource_id": ds_ids["gold_price_comparison_by_platform"],
            "row": 2,
            "width": 6,
            "height": 50,
            "params": {
                "viz_type": "echarts_timeseries_bar",
                "x_axis": "category",
                "groupby": ["platform_name"],
                "metrics": [_sql_metric("AVG(median_price_idr)", "Avg Median Price (IDR)")],
                "color_scheme": CVD_SAFE_SCHEME,
                "y_axis_format": ",.0f",
                "y_axis_title": "Price (IDR)",
                "y_axis_title_margin": 60,
                "y_axis_title_position": "Left",
                "y_axis_bounds": [0, None],
                "show_legend": True,
                "legendType": "plain",
                "legendOrientation": "top",
                "show_value": True,
                "rich_tooltip": True,
                "bar_stacked": False,
            },
        },
        {
            "slice_name": "Discount Frequency (%) vs Avg Depth (%) by Category & Platform",
            "viz_type": "echarts_timeseries_bar",
            "datasource_id": ds_ids["gold_discount_trends"],
            "row": 2,
            "width": 6,
            "height": 50,
            "params": {
                "viz_type": "echarts_timeseries_bar",
                "x_axis": "category",
                "groupby": ["platform_name"],
                "metrics": [
                    _sql_metric("AVG(discount_frequency_pct)", "Freq (%)"),
                    _sql_metric("AVG(avg_discount_depth_pct)", "Depth (%)"),
                ],
                "color_scheme": CVD_SAFE_SCHEME,
                "y_axis_format": ".1f",
                "y_axis_title": "Percentage (%)",
                "y_axis_title_margin": 55,
                "y_axis_title_position": "Left",
                "y_axis_bounds": [0, 100],
                "show_legend": True,
                "legendType": "plain",
                "legendOrientation": "top",
                "show_value": True,
                "rich_tooltip": True,
                "bar_stacked": False,
            },
        },
        # Row 3 (Pricing Recommendation Comparison Bar — full width)
        {
            "slice_name": "Recommended Price vs Competitor Median by Category (IDR)",
            "viz_type": "echarts_timeseries_bar",
            "datasource_id": ds_ids["gold_recommendation_vs_competitor"],
            "row": 3,
            "width": 12,
            "height": 44,
            "params": {
                "viz_type": "echarts_timeseries_bar",
                "x_axis": "category",
                "groupby": [],
                "metrics": [
                    _sql_metric("AVG(competitor_median_idr)", "Competitor Median (IDR)"),
                    _sql_metric("AVG(recommended_price_idr)", "Recommended Price (IDR)"),
                ],
                "color_scheme": CVD_SAFE_SCHEME,
                "y_axis_format": ",.0f",
                "y_axis_title": "Price (IDR)",
                "y_axis_title_margin": 60,
                "y_axis_title_position": "Left",
                "y_axis_bounds": [0, None],
                "show_legend": True,
                "legendType": "plain",
                "legendOrientation": "top",
                "show_value": True,
                "rich_tooltip": True,
                "bar_stacked": False,
            },
        },
        # Row 4 (SKU Pricing Recommendations Table — full 12-col width, zero overflow)
        {
            "slice_name": "SKU Pricing Recommendations vs Competitor Range",
            "viz_type": "table",
            "datasource_id": ds_ids["gold_recommendation_vs_competitor"],
            "row": 4,
            "width": 12,
            "height": 54,
            "params": {
                "viz_type": "table",
                "query_mode": "raw",
                "all_columns": [
                    "category",
                    "brand",
                    "canonical_name",
                    "pack_size_label",
                    "competitor_min_idr",
                    "competitor_median_idr",
                    "recommended_price_idr",
                    "delta_vs_median_pct",
                    "pricing_rule_applied",
                    "model_version",
                ],
                "row_limit": 50,
                "include_search": True,
                "show_cell_bars": False,
                "page_length": 10,
            },
        },
    ]


def _build_position_json(title: str, created_charts: list[dict]) -> dict:
    """Build clean 3-row, 12-column Superset dashboard grid layout."""
    pos: dict = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"children": ["GRID_ID"], "id": "ROOT_ID", "type": "ROOT"},
        "HEADER_ID": {"id": "HEADER_ID", "meta": {"text": title}, "type": "HEADER"},
        "GRID_ID": {"children": [], "id": "GRID_ID", "parents": ["ROOT_ID"], "type": "GRID"},
    }

    rows: dict[int, list[dict]] = {}
    for ch in created_charts:
        rows.setdefault(ch["row"], []).append(ch)

    for row_num in sorted(rows):
        row_id = f"ROW-bfi-{row_num}"
        pos["GRID_ID"]["children"].append(row_id)
        pos[row_id] = {
            "children": [],
            "id": row_id,
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
            "parents": ["ROOT_ID", "GRID_ID"],
            "type": "ROW",
        }
        for ch in rows[row_num]:
            chart_node_id = f"CHART-bfi-{ch['id']}"
            pos[row_id]["children"].append(chart_node_id)
            pos[chart_node_id] = {
                "children": [],
                "id": chart_node_id,
                "meta": {
                    "chartId": ch["id"],
                    "height": ch["height"],
                    "sliceName": ch["slice_name"],
                    "uuid": ch["uuid"],
                    "width": ch["width"],
                },
                "parents": ["ROOT_ID", "GRID_ID", row_id],
                "type": "CHART",
            }
    return pos


def main() -> None:
    client = SupersetClient(SUPERSET_URL)
    client.login(SUPERSET_USER, SUPERSET_PASSWORD)

    # 1. Database connection (gold only)
    db_name = "BFI Finance Gold (PostgreSQL)"
    existing_dbs = client.call("GET", "/api/v1/database/?q=(page_size:100)").get("result", [])
    db_id = next((d["id"] for d in existing_dbs if d.get("database_name") == db_name), None)
    if db_id is None:
        sqlalchemy_uri = (
            f"postgresql+psycopg2://{parse.quote_plus(PG_USER)}:{parse.quote_plus(PG_PASSWORD)}"
            f"@{PG_HOST}:{PG_PORT}/{PG_DB}"
        )
        created = client.call(
            "POST",
            "/api/v1/database/",
            {
                "database_name": db_name,
                "sqlalchemy_uri": sqlalchemy_uri,
                "expose_in_sqllab": True,
                "allow_ctas": False,
                "allow_cvas": False,
                "allow_dml": False,
            },
        )
        db_id = created["id"]
        print(f"[OK] Registered database '{db_name}' (id={db_id})")
    else:
        print(f"[SKIP] Database '{db_name}' already exists (id={db_id})")

    # 2. Virtual SQL datasets
    existing_ds = {
        d.get("table_name"): d["id"]
        for d in client.call("GET", "/api/v1/dataset/?q=(page_size:100)").get("result", [])
    }
    ds_ids: dict[str, int] = {}
    for table_name, filename in DATASETS:
        sql_text = (QUERIES_DIR / filename).read_text(encoding="utf-8")
        if table_name in existing_ds:
            ds_id = existing_ds[table_name]
            client.call("PUT", f"/api/v1/dataset/{ds_id}", {"sql": sql_text})
            ds_ids[table_name] = ds_id
            print(f"[UPDATE] Refreshed SQL for dataset '{table_name}' (id={ds_id})")
        else:
            ds = client.call(
                "POST",
                "/api/v1/dataset/",
                {"database": db_id, "schema": "gold", "table_name": table_name, "sql": sql_text},
            )
            ds_ids[table_name] = ds["id"]
            print(f"[OK] Created virtual dataset '{table_name}' (id={ds['id']})")
        client.call("PUT", f"/api/v1/dataset/{ds_ids[table_name]}/refresh")

    # 3. Dashboard container
    dash_title = "BFI Competitor Price Analytics"
    existing_dash = client.call("GET", "/api/v1/dashboard/?q=(page_size:100)").get("result", [])
    dash_id = next((d["id"] for d in existing_dash if d.get("dashboard_title") == dash_title), None)
    if dash_id is None:
        dash = client.call(
            "POST",
            "/api/v1/dashboard/",
            {"dashboard_title": dash_title, "published": True},
        )
        dash_id = dash["id"]
        print(f"[OK] Created dashboard '{dash_title}' (id={dash_id})")
    else:
        print(f"[SKIP] Dashboard '{dash_title}' already exists (id={dash_id})")

    # 4. Charts (idempotent upsert by slice_name)
    existing_charts = {
        c.get("slice_name"): c
        for c in client.call("GET", "/api/v1/chart/?q=(page_size:100)").get("result", [])
    }
    created_charts: list[dict] = []
    for spec in _chart_specs(ds_ids):
        params = dict(spec["params"])
        params["datasource"] = f"{spec['datasource_id']}__table"
        body = {
            "slice_name": spec["slice_name"],
            "viz_type": spec["viz_type"],
            "datasource_id": spec["datasource_id"],
            "datasource_type": "table",
            "params": json.dumps(params),
            "dashboards": [dash_id],
        }
        if spec["slice_name"] in existing_charts:
            cid = existing_charts[spec["slice_name"]]["id"]
            res = client.call("PUT", f"/api/v1/chart/{cid}", body)
            chart_uuid = res.get("result", {}).get("uuid") or existing_charts[spec["slice_name"]].get("uuid") or str(uuid.uuid4())
            print(f"[UPDATE] Chart '{spec['slice_name']}' (id={cid})")
        else:
            res = client.call("POST", "/api/v1/chart/", body)
            cid = res["id"]
            chart_uuid = res.get("result", {}).get("uuid") or str(uuid.uuid4())
            print(f"[OK] Created chart '{spec['slice_name']}' (id={cid})")

        created_charts.append(
            {
                "id": cid,
                "uuid": chart_uuid,
                "slice_name": spec["slice_name"],
                "row": spec["row"],
                "width": spec["width"],
                "height": spec["height"],
            }
        )

    # 5. Assemble 4-row 12-column grid layout & WCAG 1.4.11 (>= 3.0:1) CVD-safe colors
    position_json = _build_position_json(dash_title, created_charts)
    wcag_colors = {
        "Klik Indomaret": "#1F5A99",
        "Tokopedia": "#C85A00",
        "Competitor Median (IDR)": "#1F5A99",
        "Recommended Price (IDR)": "#006B5E",
        "Freq (%), Klik Indomaret": "#1F5A99",
        "Depth (%), Klik Indomaret": "#4A3F8C",
        "Freq (%), Tokopedia": "#C85A00",
        "Depth (%), Tokopedia": "#006B5E",
    }
    json_metadata = {
        "color_scheme": CVD_SAFE_SCHEME,
        "refresh_frequency": 0,
        "label_colors": wcag_colors,
        "shared_label_colors": wcag_colors,
        "cross_filters_enabled": True,
    }
    client.call(
        "PUT",
        f"/api/v1/dashboard/{dash_id}",
        {
            "dashboard_title": dash_title,
            "published": True,
            "position_json": json.dumps(position_json),
            "json_metadata": json.dumps(json_metadata),
        },
    )
    print(f"[DONE] Dashboard '{dash_title}' published with {len(created_charts)} charts -> {SUPERSET_URL}/superset/dashboard/{dash_id}/")


if __name__ == "__main__":
    main()
