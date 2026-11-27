import argparse
import logging
import time

from playwright.sync_api import sync_playwright

from observability import (
    extract_with_fallback,
    get_json_logger,
    load_crawler_config,
    log_event,
)
from raw_loader import (
    CRAWLER_VERSION,
    make_payload_hash,
    make_record_id,
    utcnow_iso,
)

BASE_URL = "https://www.klikindomaret.com"
logger = get_json_logger("bfi.crawler.klikindomaret")

_SRC_CFG = load_crawler_config()["sources"]["klikindomaret"]
CATEGORIES: dict[str, str] = _SRC_CFG["categories"]
API_URL_MARKER: str = _SRC_CFG["api_url_marker"]
FIELDS: dict[str, list[str]] = _SRC_CFG["field_fallbacks"]


def _iter_product_nodes(node):
    if isinstance(node, list):
        for item in node:
            yield from _iter_product_nodes(item)
    elif isinstance(node, dict):
        name_val = extract_with_fallback(node, FIELDS["name"])
        price_val = extract_with_fallback(node, FIELDS["price"])
        if name_val is not None and price_val is not None:
            yield node
        else:
            for val in node.values():
                yield from _iter_product_nodes(val)


def parse_products(
    payload,
    category_name: str,
    seen_ids: set[str],
    source_url: str = "",
) -> list[dict]:
    rows = []
    crawled_at = utcnow_iso()

    for node in _iter_product_nodes(payload):
        if not isinstance(node, dict):
            continue
        name = extract_with_fallback(node, FIELDS["name"])
        price = extract_with_fallback(node, FIELDS["price"])
        if not name or price is None:
            continue

        raw_id = extract_with_fallback(node, FIELDS["product_id"])
        key = str(raw_id or name)
        if key in seen_ids:
            continue
        seen_ids.add(key)

        raw_orig = extract_with_fallback(node, FIELDS["original_price"])
        orig_price = raw_orig if raw_orig and raw_orig >= price else price
        disc_text = extract_with_fallback(node, FIELDS["discount"])
        discount = disc_text or (
            f"{round(((orig_price - price) / orig_price) * 100)}%"
            if orig_price > price
            else "0%"
        )

        desc_list = node.get("descriptionList")
        first_desc = (
            desc_list[0].get("content")
            if isinstance(desc_list, list)
            and desc_list
            and isinstance(desc_list[0], dict)
            else None
        )
        detail = (
            first_desc
            or node.get("description")
            or node.get("brandName")
            or node.get("uom")
            or "N/A"
        )
        slug = extract_with_fallback(node, FIELDS["permalink"], "")
        clean_slug = str(slug).lstrip("/")
        full_url = (
            slug if str(slug).startswith("http")
            else (f"{BASE_URL}/xpress/{clean_slug}" if slug else "")
        )

        rows.append(
            {
                "record_id": make_record_id(
                    "Klik Indomaret", key, crawled_at
                ),
                "kategori": category_name,
                "nama_produk": str(name).strip(),
                "price": price,
                "original_price": orig_price,
                "discount": discount,
                "detail_produk": str(detail).replace("\n", " ").strip(),
                "platform": "Klik Indomaret",
                "url": full_url,
                "source_url": source_url,
                "crawler_version": CRAWLER_VERSION,
                "payload_hash": make_payload_hash(node),
                "raw_payload": node,
                "crawled_at": crawled_at,
            }
        )
    return rows


def scrape_klikindomaret_api(
    category: str = "Food",
    scroll_times: int = 5,
    headless: bool = False,
) -> list[dict]:
    if category not in CATEGORIES:
        raise ValueError(f"Kategori tidak dikenal: {category}")

    cat_url = CATEGORIES[category]
    results: list[dict] = []
    seen_ids: set[str] = set()
    active = False

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        ua = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
        context = browser.new_context(
            user_agent=ua,
            viewport={"width": 1280, "height": 800},
            geolocation={"latitude": -6.175392, "longitude": 106.827153},
            permissions=["geolocation"],
        )
        page = context.new_page()

        def on_response(response):
            if not active or response.status != 200:
                return
            if API_URL_MARKER not in response.url:
                return
            try:
                items = parse_products(
                    response.json(), category, seen_ids, cat_url
                )
                if items:
                    results.extend(items)
                    log_event(
                        logger, logging.INFO, "api_hit", "Batch parsed",
                        source="klikindomaret", count=len(items),
                    )
            except Exception:
                pass

        page.on("response", on_response)

        log_event(
            logger, logging.INFO, "category_start", "Opening category",
            source="klikindomaret", category=category, url=cat_url,
        )
        active = True
        try:
            resp = page.goto(
                cat_url, wait_until="domcontentloaded", timeout=60000
            )
            status = resp.status if resp else 0
            log_event(
                logger, logging.INFO, "http_response", "Category loaded",
                source="klikindomaret", status=status, url=page.url,
            )
            if status == 403:
                log_event(
                    logger, logging.WARNING, "antibot_blocked",
                    "Blocked by HTTP 403", source="klikindomaret",
                )
            else:
                time.sleep(4)
                modal_sel = (
                    "button:has-text('Tutup'), "
                    "button[aria-label='Close'], .modal-close"
                )
                close_btn = page.locator(modal_sel).first
                if close_btn.is_visible(timeout=1500):
                    close_btn.click()
                for _ in range(scroll_times):
                    page.mouse.wheel(0, 2500)
                    time.sleep(2)
        except Exception as exc:
            log_event(
                logger, logging.ERROR, "navigation_error", str(exc),
                source="klikindomaret", category=category,
            )

        active = False
        browser.close()

    log_event(
        logger, logging.INFO, "extract_done", "Klik Indomaret extract done",
        source="klikindomaret", category=category, records=len(results),
    )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--category", choices=list(CATEGORIES), default="Food"
    )
    args = parser.parse_args()
    scrape_klikindomaret_api(category=args.category)
