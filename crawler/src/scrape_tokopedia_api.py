import logging
import re
import time
from urllib.parse import quote_plus, unquote_plus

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

BASE_URL = "https://www.tokopedia.com"
JAKARTA_GEO = {"latitude": -6.175392, "longitude": 106.827153}
logger = get_json_logger("bfi.crawler.tokopedia")

CHROME_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
CLIENT_HINTS = {
    "sec-ch-ua": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
}
STEALTH_INIT_SCRIPT = "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"
LAUNCH_ARGS = ["--disable-blink-features=AutomationControlled"]
NAV_MAX_ATTEMPTS = 3
NAV_BACKOFF_SECONDS = 3

_SRC_CFG = load_crawler_config()["sources"]["tokopedia"]
API_URL_MARKER: str = _SRC_CFG["api_url_marker"]
FIELDS: dict[str, list[str]] = _SRC_CFG["field_fallbacks"]
SEARCH_TARGETS: list[tuple[str, str]] = [
    (cat, kw)
    for cat, keywords in _SRC_CFG["brands_by_category"].items()
    for kw in keywords
]

BLOCK_MARKERS = (
    "verify you are human",
    "just a moment",
    "access denied",
    "captcha",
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
    payload,
    category: str,
    seen_ids: set[str],
    source_url: str = "",
) -> list[dict]:
    rows: list[dict] = []
    crawled_at = utcnow_iso()

    def walk(node):
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return

        name = extract_with_fallback(node, FIELDS["name"])
        raw_price = extract_with_fallback(node, FIELDS["price"])
        if isinstance(name, str) and len(name.strip()) >= 3 and "shop" in node and raw_price is not None:
            price = _parse_price(raw_price)
            orig = _parse_price(extract_with_fallback(node, FIELDS["original_price"]))
            disc_raw = extract_with_fallback(node, FIELDS["discount_pct"])

            if price:
                raw_id = extract_with_fallback(node, FIELDS["product_id"])
                raw_url = extract_with_fallback(node, FIELDS["url"])
                key = str(raw_id or raw_url or name)
                if key not in seen_ids:
                    seen_ids.add(key)
                    orig = orig if orig and orig >= price else price
                    discount = (
                        f"{disc_raw}%"
                        if disc_raw not in (None, "", 0, "0") and not str(disc_raw).endswith("%")
                        else (
                            str(disc_raw)
                            if disc_raw not in (None, "", 0, "0")
                            else (f"{round(((orig - price) / orig) * 100)}%" if orig > price else "0%")
                        )
                    )
                    shop = node.get("shop") if isinstance(node.get("shop"), dict) else {}
                    detail = " - ".join(p for p in (shop.get("name"), shop.get("city")) if p) or "N/A"
                    rows.append(
                        {
                            "record_id": make_record_id("Tokopedia", key, crawled_at),
                            "kategori": category,
                            "nama_produk": name.strip(),
                            "price": price,
                            "original_price": orig,
                            "discount": discount,
                            "detail_produk": detail.replace("\n", " ").strip(),
                            "platform": "Tokopedia",
                            "url": _normalize_url(raw_url),
                            "source_url": source_url,
                            "crawler_version": CRAWLER_VERSION,
                            "payload_hash": make_payload_hash(node),
                            "raw_payload": node,
                            "crawled_at": crawled_at,
                        }
                    )
                return

        for value in node.values():
            walk(value)

    walk(payload)
    return rows


def scrape_tokopedia(
    targets: list[tuple[str, str]] | None = None,
    scroll_times: int = 2,
    headless: bool = False,
) -> list[dict]:
    search_list = targets or SEARCH_TARGETS
    results: list[dict] = []
    seen_ids: set[str] = set()
    current_category = ""
    current_keyword = ""
    current_source_url = ""

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless, args=LAUNCH_ARGS)
        context = browser.new_context(
            user_agent=CHROME_UA,
            viewport={"width": 1366, "height": 850},
            locale="id-ID",
            timezone_id="Asia/Jakarta",
            geolocation=JAKARTA_GEO,
            permissions=["geolocation"],
            extra_http_headers=CLIENT_HINTS,
        )
        context.add_init_script(STEALTH_INIT_SCRIPT)
        page = context.new_page()

        def on_response(response):
            if not current_category or response.status != 200:
                return
            if API_URL_MARKER not in response.url:
                return
            post_data = unquote_plus(response.request.post_data or "").lower()
            if current_keyword and current_keyword.lower() not in post_data:
                return
            try:
                items = parse_products(
                    response.json(), current_category, seen_ids, current_source_url
                )
                if items:
                    results.extend(items)
                    log_event(
                        logger,
                        logging.INFO,
                        "api_hit",
                        "GraphQL batch parsed",
                        source="tokopedia",
                        category=current_category,
                        keyword=current_keyword,
                        count=len(items),
                    )
            except Exception:
                pass

        page.on("response", on_response)

        for idx, (cat_name, keyword) in enumerate(search_list):
            search_url = f"{BASE_URL}/search?q={quote_plus(keyword)}&st=product"
            log_event(
                logger,
                logging.INFO,
                "keyword_start",
                "Searching Tokopedia keyword",
                source="tokopedia",
                category=cat_name,
                keyword=keyword,
            )
            current_category = cat_name
            current_keyword = keyword
            current_source_url = search_url

            try:
                resp = None
                status = 0
                for attempt in range(1, NAV_MAX_ATTEMPTS + 1):
                    try:
                        resp = page.goto(search_url, wait_until="domcontentloaded", timeout=45000)
                        status = resp.status if resp else 0
                        break
                    except Exception as nav_exc:
                        if attempt == NAV_MAX_ATTEMPTS:
                            raise
                        log_event(
                            logger,
                            logging.WARNING,
                            "navigation_retry",
                            f"Retry {attempt}/{NAV_MAX_ATTEMPTS - 1} after navigation failure",
                            source="tokopedia",
                            keyword=keyword,
                            error=str(nav_exc).splitlines()[0][:200],
                        )
                        time.sleep(NAV_BACKOFF_SECONDS * attempt)
                log_event(
                    logger,
                    logging.INFO,
                    "http_response",
                    "Search page loaded",
                    source="tokopedia",
                    status=status,
                    url=page.url[:100],
                )
                page.wait_for_timeout(4000)

                body = " ".join((page.inner_text("body") or "").split())
                marker = next((m for m in BLOCK_MARKERS if m in body.lower()), None)
                if status in (403, 429, 503) or marker:
                    log_event(
                        logger,
                        logging.WARNING,
                        "antibot_blocked",
                        "Tokopedia anti-bot triggered",
                        source="tokopedia",
                        status=status,
                        marker=marker,
                    )
                    break

                for _ in range(scroll_times):
                    page.mouse.wheel(0, 2200)
                    time.sleep(2)
            except Exception as exc:
                log_event(
                    logger,
                    logging.ERROR,
                    "navigation_error",
                    str(exc),
                    source="tokopedia",
                    keyword=keyword,
                )

            if idx < len(search_list) - 1:
                time.sleep(2)
            current_category = ""
            current_keyword = ""
            current_source_url = ""

        browser.close()

    log_event(
        logger,
        logging.INFO,
        "extract_done",
        "Tokopedia extract done",
        source="tokopedia",
        records=len(results),
    )
    return results


if __name__ == "__main__":
    scrape_tokopedia()
