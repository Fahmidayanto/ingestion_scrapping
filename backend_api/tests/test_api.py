import os
import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

API_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(API_ROOT))

from app.main import app  # noqa: E402

client = TestClient(app)

TEST_ENV = {
    "ANALYST_API_KEY": "test-analyst-key",
    "ADMIN_API_KEY": "test-admin-key",
}


def test_health_and_openapi():
    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_openapi = client.get("/openapi.json")
    assert r_openapi.status_code == 200
    paths = set(r_openapi.json()["paths"].keys())
    assert {
        "/health",
        "/api/v1/products",
        "/api/v1/prices",
        "/api/v1/recommendations",
        "/api/v1/recommendations/run",
    }.issubset(paths)


def test_auth_rejects_missing_and_invalid_key():
    with patch.dict(os.environ, TEST_ENV, clear=False):
        r_missing = client.get("/api/v1/products")
        assert r_missing.status_code == 401

        r_bad = client.get("/api/v1/products", headers={"X-API-Key": "wrong-key"})
        assert r_bad.status_code == 401


def test_analyst_read_endpoints_ok():
    now = datetime(2026, 11, 27, 3, 0, 0, tzinfo=timezone.utc)
    sample_products = {
        "total": 1,
        "limit": 20,
        "offset": 0,
        "items": [
            {
                "master_product_id": "m1",
                "canonical_name": "Bango Kecap Manis 210ml",
                "category": "Food",
                "brand": "bango",
                "pack_size_label": "210ml",
                "is_bundle": False,
                "platform_count": 2,
                "observation_count": 2,
            }
        ],
    }
    sample_prices = {
        "total": 1,
        "limit": 20,
        "offset": 0,
        "items": [
            {
                "record_id": "p1",
                "master_product_id": "m1",
                "canonical_name": "Bango Kecap Manis 210ml",
                "platform_name": "Tokopedia",
                "category": "Food",
                "brand": "bango",
                "crawl_date": date(2026, 11, 27),
                "price": Decimal("15000.00"),
                "original_price": Decimal("18000.00"),
                "discount_pct": Decimal("16.67"),
                "crawled_at": now,
            }
        ],
    }
    sample_recs = {
        "total": 1,
        "limit": 20,
        "offset": 0,
        "items": [
            {
                "recommendation_id": "r1",
                "master_product_id": "m1",
                "canonical_name": "Bango Kecap Manis 210ml",
                "category": "Food",
                "recommendation_date": date(2026, 11, 27),
                "competitor_min_price": Decimal("15000.00"),
                "competitor_median_price": Decimal("16000.00"),
                "competitor_max_price": Decimal("17000.00"),
                "recommended_price": Decimal("15520.00"),
                "model_version": "api_batch_v1.0",
                "generated_at": now,
            }
        ],
    }

    headers = {"X-API-Key": TEST_ENV["ANALYST_API_KEY"]}
    with (
        patch.dict(os.environ, TEST_ENV, clear=False),
        patch("app.api.v1.routes.gold_service.list_products", return_value=sample_products),
        patch("app.api.v1.routes.gold_service.list_prices", return_value=sample_prices),
        patch("app.api.v1.routes.gold_service.list_recommendations", return_value=sample_recs),
    ):
        r1 = client.get("/api/v1/products?category=Food", headers=headers)
        r2 = client.get("/api/v1/prices?platform=tokopedia", headers=headers)
        r3 = client.get("/api/v1/recommendations", headers=headers)

    assert r1.status_code == 200 and r1.json()["total"] == 1
    assert r2.status_code == 200 and r2.json()["items"][0]["platform_name"] == "Tokopedia"
    assert r3.status_code == 200 and r3.json()["items"][0]["model_version"] == "api_batch_v1.0"


def test_rbac_blocks_analyst_and_allows_admin_batch_run():
    now = datetime(2026, 11, 27, 3, 15, 0, tzinfo=timezone.utc)
    batch_result = {
        "status": "completed",
        "model_version": "ci_batch_v1.0",
        "recommendation_date": date(2026, 11, 27),
        "products_processed": 560,
        "generated_at": now,
    }
    payload = {"discount_below_median_pct": 3.0, "margin_floor_pct": 95.0, "model_version": "ci_batch_v1.0"}

    with (
        patch.dict(os.environ, TEST_ENV, clear=False),
        patch("app.api.v1.routes.gold_service.trigger_recommendation_batch", return_value=batch_result),
    ):
        r_analyst = client.post(
            "/api/v1/recommendations/run",
            headers={"X-API-Key": TEST_ENV["ANALYST_API_KEY"]},
            json=payload,
        )
        assert r_analyst.status_code == 403

        r_admin = client.post(
            "/api/v1/recommendations/run",
            headers={"X-API-Key": TEST_ENV["ADMIN_API_KEY"]},
            json=payload,
        )
        assert r_admin.status_code == 200
        body = r_admin.json()
        assert body["products_processed"] == 560
        assert body["triggered_by_role"] == "admin"


def test_input_validation_rejects_invalid_params():
    with patch.dict(os.environ, TEST_ENV, clear=False):
        r_limit = client.get(
            "/api/v1/products?limit=999",
            headers={"X-API-Key": TEST_ENV["ANALYST_API_KEY"]},
        )
        assert r_limit.status_code == 422

        r_batch = client.post(
            "/api/v1/recommendations/run",
            headers={"X-API-Key": TEST_ENV["ADMIN_API_KEY"]},
            json={"discount_below_median_pct": 99.0},
        )
        assert r_batch.status_code == 422
