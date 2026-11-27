import json
import logging
import sys
from pathlib import Path

from unittest.mock import patch

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

import main as crawler_main  # noqa: E402
import observability as obs  # noqa: E402
import raw_loader as rl  # noqa: E402
import scrape_blibli_api as bli  # noqa: E402
import scrape_klikindomaret_api as kl  # noqa: E402
import scrape_tokopedia_api as tok  # noqa: E402


def test_klikindomaret_nested_and_flat_parse():
    payload = {
        "data": {
            "sections": [
                {
                    "items": [
                        {
                            "productId": 1,
                            "productName": "Bango Kecap Manis 210ml",
                            "price": 20000,
                            "finalPrice": 15000,
                            "permalink": "bango-210",
                            "descriptionList": [{"content": "Kecap manis."}],
                        }
                    ]
                }
            ],
            "content": [
                {"productId": 1, "productName": "Bango dup", "price": 20000},
                {"productId": 2, "productName": "Royco 100g", "price": 5000, "permalink": "royco"},
            ],
        }
    }
    rows = kl.parse_products(payload, "Food", set(), "https://www.klikindomaret.com/xpress/category/makanan")
    assert len(rows) == 2
    assert rows[0]["price"] == 15000
    assert rows[0]["original_price"] == 20000
    assert rows[0]["discount"] == "25%"
    assert rows[0]["url"] == "https://www.klikindomaret.com/xpress/bango-210"
    assert len(rows[0]["payload_hash"]) == 64


def test_tokopedia_graphql_parse():
    payload = [
        {
            "data": {
                "searchProductV5": {
                    "data": {
                        "products": [
                            {
                                "id": "10",
                                "name": "Pepsodent White 225g",
                                "price": {"number": 18000, "original": "Rp 20.000", "discountPercentage": 10},
                                "shop": {"name": "Unilever Official", "city": "Jakarta"},
                                "url": "/unilever/pepsodent-225g",
                            },
                            {
                                "id": "10",
                                "name": "Pepsodent White 225g dup",
                                "price": {"number": 18000},
                                "shop": {"name": "Unilever Official"},
                            },
                        ]
                    }
                }
            }
        }
    ]
    rows = tok.parse_products(payload, "Body Care", set(), "https://www.tokopedia.com/search?q=pepsodent&st=product")
    assert len(rows) == 1
    assert rows[0]["price"] == 18000
    assert rows[0]["original_price"] == 20000
    assert rows[0]["discount"] == "10%"
    assert rows[0]["detail_produk"] == "Unilever Official - Jakarta"
    assert rows[0]["url"] == "https://www.tokopedia.com/unilever/pepsodent-225g"


def test_blibli_parse_and_idempotent_record_id():
    payload = {
        "data": {
            "products": [
                {
                    "id": "B1",
                    "name": "Sunlight 755ml",
                    "price": {"minPrice": 14000, "strikeThroughPriceDisplay": "Rp17.500", "discount": 20},
                    "brand": "Sunlight",
                    "url": "/p/sunlight-755ml",
                }
            ]
        }
    }
    rows = bli.parse_products(payload, "Home Care", set(), "https://www.blibli.com/c2/sembako")
    assert len(rows) == 1
    assert rows[0]["discount"] == "20%"
    id1 = rl.make_record_id("Tokopedia", "10", "2026-11-27T01:00:00+00:00")
    id2 = rl.make_record_id("Tokopedia", "10", "2026-11-27T23:59:00+00:00")
    id3 = rl.make_record_id("Tokopedia", "10", "2026-11-28T00:01:00+00:00")
    assert id1 == id2
    assert id1 != id3


def test_config_load_and_fallback_extraction():
    cfg = obs.load_crawler_config()
    assert cfg["thresholds"]["min_parse_success_rate"] == 0.90
    fallbacks = cfg["sources"]["klikindomaret"]["field_fallbacks"]["name"]
    # Simulate site changing primary key 'productName' -> fallback 'title'
    drifted_node = {"title": "Kecap Bango 520ml", "sellingPrice": 24500}
    assert obs.extract_with_fallback(drifted_node, fallbacks) == "Kecap Bango 520ml"
    price_fb = cfg["sources"]["klikindomaret"]["field_fallbacks"]["price"]
    assert obs.extract_with_fallback(drifted_node, price_fb) == 24500


def test_pydantic_validation_and_threshold_alert():
    ts = "2026-11-27T03:00:00+00:00"
    valid_row = {
        "record_id": rl.make_record_id("Tokopedia", "1", ts),
        "platform": "Tokopedia",
        "kategori": "Food",
        "nama_produk": "Bimoli 1L",
        "price": 19500,
        "original_price": 22000,
        "discount": "11%",
        "detail_produk": "Official Store",
        "url": "https://www.tokopedia.com/bimoli-1l",
        "source_url": "https://www.tokopedia.com/search?q=bimoli",
        "crawler_version": "1.0.0",
        "payload_hash": rl.make_payload_hash({"id": 1}),
        "raw_payload": {"id": 1},
        "crawled_at": ts,
    }
    bad_row = dict(valid_row, price=0, nama_produk="")
    res = obs.validate_batch("tokopedia", [valid_row, bad_row], min_parse_success_rate=0.90)
    assert res["valid_records"] == 1
    assert res["dropped_records"] == 1
    assert res["parse_success_rate"] == 0.5
    assert res["alert_triggered"] is True


def test_structured_json_logger_output():
    formatter = obs.JsonFormatter()
    rec = logging.LogRecord(
        name="bfi.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello structured",
        args=(),
        exc_info=None,
    )
    rec.event = "unit_test_event"
    rec.extra_fields = {"records": 42}
    parsed = json.loads(formatter.format(rec))
    assert parsed["level"] == "INFO"
    assert parsed["event"] == "unit_test_event"
    assert parsed["records"] == 42
    assert "timestamp" in parsed


def test_parsers_survive_schema_drift_via_yaml_fallbacks():
    # Klik Indomaret drifted payload (primary keys productName/price/permalink missing)
    drifted_kl = {
        "items": [
            {
                "id": "KL99",
                "title": "Indomie Goreng 85g",
                "sellingPrice": 3200,
                "normalPrice": 4000,
                "slug": "indomie-goreng-85g",
            }
        ]
    }
    kl_rows = kl.parse_products(drifted_kl, "Food", set(), "https://www.klikindomaret.com/xpress/category/makanan")
    assert len(kl_rows) == 1
    assert kl_rows[0]["nama_produk"] == "Indomie Goreng 85g"
    assert kl_rows[0]["price"] == 3200
    assert kl_rows[0]["original_price"] == 4000
    assert kl_rows[0]["discount"] == "20%"
    assert kl_rows[0]["url"] == "https://www.klikindomaret.com/xpress/indomie-goreng-85g"

    # Tokopedia drifted payload (primary keys name/price.number/url missing)
    drifted_tok = {
        "products": [
            {
                "productId": "T99",
                "title": "Kecap Bango 520ml",
                "price": {"text": "Rp 24.000", "originalPrice": "Rp 30.000"},
                "shop": {"name": "Unilever Official", "city": "Jakarta"},
                "productUrl": "/unilever/bango-520ml",
            }
        ]
    }
    tok_rows = tok.parse_products(drifted_tok, "Food", set(), "https://www.tokopedia.com/search?q=bango")
    assert len(tok_rows) == 1
    assert tok_rows[0]["nama_produk"] == "Kecap Bango 520ml"
    assert tok_rows[0]["price"] == 24000
    assert tok_rows[0]["original_price"] == 30000
    assert tok_rows[0]["discount"] == "20%"
    assert tok_rows[0]["url"] == "https://www.tokopedia.com/unilever/bango-520ml"


def test_main_exits_99_when_zero_valid_records():
    with (
        patch.object(sys, "argv", ["main.py", "--source", "tokopedia", "--headless"]),
        patch.object(crawler_main, "run_source", return_value={"records_valid": 0, "alert_triggered": True}),
    ):
        try:
            crawler_main.main()
            raise AssertionError("Expected SystemExit(99)")
        except SystemExit as exc:
            assert exc.code == crawler_main.EXIT_CODE_EMPTY_RESULT


def test_main_exits_1_when_quality_threshold_failed():
    with (
        patch.object(sys, "argv", ["main.py", "--source", "tokopedia", "--headless"]),
        patch.object(crawler_main, "run_source", return_value={"records_valid": 5, "alert_triggered": True}),
    ):
        try:
            crawler_main.main()
            raise AssertionError("Expected SystemExit(1)")
        except SystemExit as exc:
            assert exc.code == 1


def test_main_succeeds_when_valid_records_exist():
    with (
        patch.object(sys, "argv", ["main.py", "--source", "tokopedia", "--headless"]),
        patch.object(crawler_main, "run_source", return_value={"records_valid": 5, "alert_triggered": False}),
    ):
        crawler_main.main()
