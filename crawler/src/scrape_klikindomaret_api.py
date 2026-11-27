import argparse                                                              # Parsing argumen CLI (--category)
import logging                                                               # Level log terstruktur (INFO/WARN)
import time                                                                  # Jeda tunggu render & scroll halaman

from playwright.sync_api import sync_playwright                              # Kontrol browser Chromium otomatis

from observability import (                                                  # ──┐
    extract_with_fallback,                                                   #   │ Ambil nilai field berantai YAML,
    get_json_logger,                                                         #   │ logger JSON terstruktur, dan
    load_crawler_config,                                                     #   │ loader config eksternal YAML
    log_event,                                                               #   │
)                                                                            # ──┘
from raw_loader import (                                                     # ──┐
    CRAWLER_VERSION,                                                         #   │ Import konstanta & helper
    make_payload_hash,                                                       #   │ metadata raw (record_id,
    make_record_id,                                                          #   │ payload_hash SHA-256, UTC ISO)
    utcnow_iso,                                                              #   │
)                                                                            # ──┘

BASE_URL = "https://www.klikindomaret.com"                                   # Domain utama Klik Indomaret
logger = get_json_logger("bfi.crawler.klikindomaret")                        # Logger JSON khusus Klik Indomaret

_SRC_CFG = load_crawler_config()["sources"]["klikindomaret"]                 # Muat blok config Klik Indomaret
CATEGORIES: dict[str, str] = _SRC_CFG["categories"]                          # Peta 3 kategori Xpress dari YAML
API_URL_MARKER: str = _SRC_CFG["api_url_marker"]                             # Penanda endpoint XHR katalog Xpress
FIELDS: dict[str, list[str]] = _SRC_CFG["field_fallbacks"]                   # Daftar fallback key JSON dari YAML


def _iter_product_nodes(node):                                               # Cari objek produk di JSON nested
    if isinstance(node, list):                                               # ──┐ Telusuri setiap elemen jika
        for item in node:                                                    #   │ node berbentuk array (list)
            yield from _iter_product_nodes(item)                             # ──┘
    elif isinstance(node, dict):                                             # ──┐
        name_val = extract_with_fallback(node, FIELDS["name"])               #   │ Cek nama & harga memakai
        price_val = extract_with_fallback(node, FIELDS["price"])             #   │ fallback key dari YAML agar
        if name_val is not None and price_val is not None:                   #   │ tahan perubahan skema API
            yield node                                                       #   │ lalu kirim ke parse_products()
        else:                                                                #   │ Jika hanya wrapper JSON,
            for val in node.values():                                        #   │ lanjut telusuri nilai child
                yield from _iter_product_nodes(val)                          # ──┘ secara rekursif


def parse_products(                                                          # ──┐
    payload,                                                                 #   │ Ubah payload JSON mentah menjadi
    category_name: str,                                                      #   │ list dict lengkap metadata raw
    seen_ids: set[str],                                                      #   │ & dedup in-memory via seen_ids
    source_url: str = "",                                                    #   │
) -> list[dict]:                                                             # ──┘
    rows = []                                                                # Wadah sementara produk batch ini
    crawled_at = utcnow_iso()                                                # Timestamp UTC ISO untuk Postgres

    for node in _iter_product_nodes(payload):                                # Loop tiap objek produk di JSON
        if not isinstance(node, dict):                                       # ──┐ Lewati item yang bukan
            continue                                                         # ──┘ objek JSON (dict)
        name = extract_with_fallback(node, FIELDS["name"])                   # Ambil nama produk + fallback YAML
        price = extract_with_fallback(node, FIELDS["price"])                 # Harga jual aktif + fallback YAML
        if not name or price is None:                                        # ──┐ Lewati jika nama atau harga
            continue                                                         # ──┘ tidak tersedia

        raw_id = extract_with_fallback(node, FIELDS["product_id"])           # ID unik produk dari fallback YAML
        key = str(raw_id or name)                                            # Fallback ke nama jika ID kosong
        if key in seen_ids:                                                  # ──┐ Skip jika produk sudah
            continue                                                         # ──┘ tercatat di run ini
        seen_ids.add(key)                                                    # Catat ID agar tidak dobel

        raw_orig = extract_with_fallback(node, FIELDS["original_price"])     # Harga coret/asli dari fallback YAML
        orig_price = raw_orig if raw_orig and raw_orig >= price else price   # Pastikan harga asli >= harga aktif
        disc_text = extract_with_fallback(node, FIELDS["discount"])          # Label diskon API via fallback YAML
        discount = disc_text or (                                            # ──┐
            f"{round(((orig_price - price) / orig_price) * 100)}%"           #   │ Ambil teks diskon API atau
            if orig_price > price                                            #   │ hitung persen otomatis dari
            else "0%"                                                        #   │ selisih harga asli & aktif
        )                                                                    # ──┘

        desc_list = node.get("descriptionList")                              # Ambil daftar deskripsi produk
        first_desc = (                                                       # ──┐
            desc_list[0].get("content")                                      #   │ Ambil konten deskripsi pertama
            if isinstance(desc_list, list)                                   #   │ dengan validasi tipe aman
            and desc_list                                                    #   │ agar bebas IndexError
            and isinstance(desc_list[0], dict)                               #   │
            else None                                                        #   │
        )                                                                    # ──┘
        detail = (                                                           # ──┐
            first_desc                                                       #   │ Rantai fallback detail produk
            or node.get("description")                                       #   │ jika deskripsi utama kosong
            or node.get("brandName")                                         #   │
            or node.get("uom")                                               #   │
            or "N/A"                                                         #   │
        )                                                                    # ──┘
        slug = extract_with_fallback(node, FIELDS["permalink"], "")          # Potongan path URL via fallback YAML
        clean_slug = str(slug).lstrip("/")                                   # Hapus slash awal pada slug
        full_url = (                                                         # ──┐
            slug if str(slug).startswith("http")                             #   │ Bangun URL absolut halaman
            else (f"{BASE_URL}/xpress/{clean_slug}" if slug else "")         #   │ produk Klik Indomaret Xpress
        )                                                                    # ──┘

        rows.append(                                                         # ──┐
            {                                                                #   │
                "record_id": make_record_id(                                 #   │ Hash deterministik untuk
                    "Klik Indomaret", key, crawled_at                        #   │ idempotensi layer raw
                ),                                                           #   │
                "kategori": category_name,                                   #   │ Nama kategori produk
                "nama_produk": str(name).strip(),                            #   │ Nama produk bersih
                "price": price,                                              #   │ Harga aktif (Rupiah)
                "original_price": orig_price,                                #   │ Harga coret/asli (Rupiah)
                "discount": discount,                                        #   │ Label persentase diskon
                "detail_produk": str(detail).replace("\n", " ").strip(),     #   │ Deskripsi 1 baris bersih
                "platform": "Klik Indomaret",                                #   │ Identitas platform sumber
                "url": full_url,                                             #   │ Link halaman produk penuh
                "source_url": source_url,                                    #   │ URL kategori sumber crawl
                "crawler_version": CRAWLER_VERSION,                          #   │ Versi crawler (audit trail)
                "payload_hash": make_payload_hash(node),                     #   │ SHA-256 JSON mentah
                "raw_payload": node,                                         #   │ Payload JSON as-is (JSONB)
                "crawled_at": crawled_at,                                    #   │ Timestamp UTC (TIMESTAMPTZ)
            }                                                                #   │
        )                                                                    # ──┘
    return rows                                                              # Kembalikan batch produk valid


def scrape_klikindomaret_api(                                                # ──┐
    category: str = "Food",                                                  #   │ Extract murni: launch browser,
    scroll_times: int = 5,                                                   #   │ intercept XHR Xpress, lalu
    headless: bool = False,                                                  #   │ kembalikan list[dict] ke main
) -> list[dict]:                                                             # ──┘
    if category not in CATEGORIES:                                           # ──┐ Validasi nama kategori agar
        raise ValueError(f"Kategori tidak dikenal: {category}")              # ──┘ fail-fast sebelum buka browser

    cat_url = CATEGORIES[category]                                           # URL target 1 kategori dari YAML
    results: list[dict] = []                                                 # Penampung seluruh produk terkumpul
    seen_ids: set[str] = set()                                               # Set ID unik anti-duplikat
    active = False                                                           # Flag penanda sesi crawl aktif

    with sync_playwright() as p:                                             # Nyalakan Playwright + auto-cleanup
        browser = p.chromium.launch(headless=headless)                       # Buka browser Chromium
        ua = (                                                               # ──┐
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "                     #   │ Identitas User-Agent
            "AppleWebKit/537.36 (KHTML, like Gecko) "                        #   │ browser Chrome 124
            "Chrome/124.0.0.0 Safari/537.36"                                 #   │ Windows desktop
        )                                                                    # ──┘
        context = browser.new_context(                                       # ──┐
            user_agent=ua,                                                   #   │ Buat sesi Incognito bersih,
            viewport={"width": 1280, "height": 800},                         #   │ layar desktop 1280 x 800, dan
            geolocation={"latitude": -6.175392, "longitude": 106.827153},    #   │ kunci GPS Jakarta Pusat
            permissions=["geolocation"],                                     #   │ agar storeCode konsisten
        )                                                                    # ──┘
        page = context.new_page()                                            # Buka 1 tab browser baru

        def on_response(response):                                           # Callback penyadap HTTP response
            if not active or response.status != 200:                         # ──┐ Abaikan jika sesi belum aktif
                return                                                       # ──┘ atau HTTP status bukan 200
            if API_URL_MARKER not in response.url:                           # ──┐ Filter hanya endpoint API
                return                                                       # ──┘ katalog Klik Indomaret Xpress
            try:                                                             # ──┐
                items = parse_products(                                      #   │ Parse JSON produk & gabung
                    response.json(), category, seen_ids, cat_url             #   │ ke list utama results
                )                                                            #   │
                if items:                                                    #   │
                    results.extend(items)                                    #   │
                    log_event(                                               #   │ Catat hit API dalam format
                        logger, logging.INFO, "api_hit", "Batch parsed",     #   │ JSON terstruktur
                        source="klikindomaret", count=len(items),            #   │
                    )                                                        #   │
            except Exception:                                                #   │ Abaikan respons non-JSON/error
                pass                                                         # ──┘ agar listener tidak crash

        page.on("response", on_response)                                     # Pasang listener network ke tab

        log_event(                                                           # ──┐ Log awal kategori dalam
            logger, logging.INFO, "category_start", "Opening category",      #   │ format JSON terstruktur
            source="klikindomaret", category=category, url=cat_url,          #   │
        )                                                                    # ──┘
        active = True                                                        # Aktifkan penangkapan response
        try:                                                                 # ──┐
            resp = page.goto(                                                #   │ Buka URL kategori, tunggu HTML
                cat_url, wait_until="domcontentloaded", timeout=60000        #   │ selesai dimuat (maks 60 s)
            )                                                                #   │
            status = resp.status if resp else 0                              #   │ Ambil kode status HTTP
            log_event(                                                       #   │ Catat kode status HTTP
                logger, logging.INFO, "http_response", "Category loaded",    #   │ & URL akhir halaman
                source="klikindomaret", status=status, url=page.url,         #   │
            )                                                                #   │
            if status == 403:                                                #   │ Deteksi blokir anti-bot 403
                log_event(                                                   #   │ Fail-fast tanpa bypass,
                    logger, logging.WARNING, "antibot_blocked",              #   │ emit alert JSON WARNING
                    "Blocked by HTTP 403", source="klikindomaret",           #   │
                )                                                            #   │
            else:                                                            #   │
                time.sleep(4)                                                #   │ Tunggu XHR awal & render UI
                modal_sel = (                                                #   │
                    "button:has-text('Tutup'), "                             #   │ Selector tombol tutup modal
                    "button[aria-label='Close'], .modal-close"               #   │ jika popup muncul
                )                                                            #   │
                close_btn = page.locator(modal_sel).first                    #   │ Ambil tombol tutup pertama
                if close_btn.is_visible(timeout=1500):                       #   │ Klik jika terlihat (1.5 s)
                    close_btn.click()                                        #   │
                                                                             #   │
                for _ in range(scroll_times):                                #   │ Scroll 5x ke bawah (2500 px)
                    page.mouse.wheel(0, 2500)                                #   │ untuk memicu lazy-load API
                    time.sleep(2)                                            #   │ Jeda 2 s tiap scroll
        except Exception as exc:                                             #   │ Tangkap error navigasi/timeout
            log_event(                                                       #   │ Catat error terstruktur agar
                logger, logging.ERROR, "navigation_error", str(exc),         #   │ mudah ditelusuri & browser
                source="klikindomaret", category=category,                   #   │ tetap ditutup rapi
            )                                                                # ──┘

        active = False                                                       # Matikan penangkapan response
        browser.close()                                                      # Tutup Chromium & bebaskan RAM

    log_event(                                                               # ──┐ Ringkasan jumlah extract
        logger, logging.INFO, "extract_done", "Klik Indomaret extract done", #   │ dalam JSON terstruktur
        source="klikindomaret", category=category, records=len(results),     #   │
    )                                                                        # ──┘
    return results                                                           # Kembalikan list produk ke main.py


if __name__ == "__main__":                                                   # ──┐
    parser = argparse.ArgumentParser()                                       #   │ Uji extract langsung tanpa DB
    parser.add_argument(                                                     #   │ (untuk load ke Postgres gunakan
        "--category", choices=list(CATEGORIES), default="Food"               #   │ src/main.py --source klikindomaret)
    )                                                                        #   │
    args = parser.parse_args()                                               #   │
    scrape_klikindomaret_api(category=args.category)                         # ──┘
