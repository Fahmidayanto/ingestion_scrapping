import re
import time

from playwright.sync_api import sync_playwright

from raw_loader import (
    CRAWLER_VERSION,
    make_payload_hash,
    make_record_id,
    utcnow_iso,
)

BASE_URL = "https://www.blibli.com"
JAKARTA_GEO = {"latitude": -6.175392, "longitude": 106.827153}

CATEGORIES = {
    "Sembako & Bumbu Masak": f"{BASE_URL}/c2/sembako-bumbu-masak/MA-1000160",
}

BLOCK_MARKERS = (
    "ada aktivitas yang tidak biasa",
    "verify you are human",
    "just a moment",
    "access denied",
    "captcha",
    "akamai",
)


def _parse_price(val) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return int(round(val)) if val > 0 else None
    digits = "".join(re.findall(r"\d+", str(val)))
    return int(digits) if digits else None


def _normalize_url(raw_url: str | None) -> str:
    if not raw_url:
        return ""
    text = str(raw_url).strip()
    if text.startswith("http"):
        return text
    return f"https:{text}" if text.startswith("//") else f"{BASE_URL}/{text.lstrip('/')}"


def parse_products(
    payload, category: str, seen_ids: set[str], source_url: str = ""
) -> list[dict]:
    data = payload.get("data") if isinstance(payload, dict) else None
    items = data.get("products") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []

    rows: list[dict] = []
    crawled_at = utcnow_iso()

    for node in items:
        if not isinstance(node, dict):
            continue
        name = node.get("name")
        price_obj = node.get("price") if isinstance(node.get("price"), dict) else {}
        price = _parse_price(
            price_obj.get("minPrice")
            or price_obj.get("offerPrice")
            or price_obj.get("priceDisplay")
            or node.get("price")
        )
        if not name or not price:
            continue

        key = str(node.get("id") or node.get("itemSku") or node.get("sku") or name)
        if key in seen_ids:
            continue
        seen_ids.add(key)

        orig = _parse_price(
            price_obj.get("strikeThroughPriceDisplay")
            or price_obj.get("listPrice")
            or price_obj.get("maxPrice")
        )
        orig = orig if orig and orig >= price else price
        disc_raw = price_obj.get("discount") or node.get("discountPercentage")
        discount = (
            f"{disc_raw}%" if disc_raw not in (None, "", 0, "0") and not str(disc_raw).endswith("%")
            else (str(disc_raw) if disc_raw not in (None, "", 0, "0") else (
                f"{round(((orig - price) / orig) * 100)}%" if orig > price else "0%"
            ))
        )

        detail = node.get("brand") or node.get("merchantName") or node.get("location") or "N/A"
        rows.append(
            {
                "record_id": make_record_id("Blibli", key, crawled_at),
                "kategori": category,
                "nama_produk": str(name).strip(),
                "price": price,
                "original_price": orig,
                "discount": discount,
                "detail_produk": str(detail).replace("\n", " ").strip(),
                "platform": "Blibli",
                "url": _normalize_url(node.get("url")),
                "source_url": source_url,
                "crawler_version": CRAWLER_VERSION,
                "payload_hash": make_payload_hash(node),
                "raw_payload": node,
                "crawled_at": crawled_at,
            }
        )
    return rows


def scrape_blibli(
    categories: dict[str, str] | None = None,
    scroll_times: int = 5,
    headless: bool = False,
) -> list[dict]:
    # ponytail: Blibli enforces anti-bot blocking on automated sessions; fail fast and use sample fallback per brief
    targets = categories or CATEGORIES
    results: list[dict] = []
    seen_ids: set[str] = set()
    current_category = ""
    current_source_url = ""

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1366, "height": 850},
            locale="id-ID",
            geolocation=JAKARTA_GEO,
            permissions=["geolocation"],
        )
        page = context.new_page()

        def on_response(response):
            if not current_category or response.status != 200:
                return
            if "blibli.com/backend/" not in response.url:
                return
            try:
                items = parse_products(
                    response.json(), current_category, seen_ids, current_source_url
                )
                if items:
                    results.extend(items)
                    print(f"  [API HIT] +{len(items)} produk")
            except Exception:
                pass

        page.on("response", on_response)

        for cat_name, cat_url in targets.items():
            print(f"\n--- Blibli: {cat_name} ---")
            current_category = cat_name
            current_source_url = cat_url
            seen_ids.clear()

            try:
                resp = page.goto(cat_url, wait_until="domcontentloaded", timeout=45000)
                status = resp.status if resp else 0
                print(f"  [HTTP] {status} | {page.url[:100]}")
                page.wait_for_timeout(4000)

                body = " ".join((page.inner_text("body") or "").split())
                marker = next((m for m in BLOCK_MARKERS if m in body.lower()), None)
                if status in (403, 429, 503) or marker:
                    print(f"  [BLOCKED] HTTP {status}, marker={marker!r}")
                    break

                for _ in range(scroll_times):
                    page.mouse.wheel(0, 2200)
                    time.sleep(2)
            except Exception as exc:
                print(f"  [ERROR] {cat_name}: {exc}")

        browser.close()

    print(f"\nExtract selesai: {len(results)} produk Blibli terkumpul.")
    return results


if __name__ == "__main__":
    scrape_blibli()
