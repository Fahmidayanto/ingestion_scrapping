# Flow Scraping Tokopedia (`scrape_tokopedia_api.py`)

Dokumentasi alur kerja script `crawler/src/scrape_tokopedia_api.py` untuk mengambil data produk Tokopedia berdasarkan 9 keyword brand (3 kategori x 3 brand) menggunakan Playwright **GraphQL Network Interception**.

## 1. Prinsip Kerja Utama

Halaman pencarian Tokopedia (`/search?q=...&st=product`) mengambil data produk melalui permintaan **GraphQL** (`POST`) ke `https://gql.tokopedia.com/graphql/` (khususnya operasi `SearchProductV5Query`).

Alih-alih scraping DOM HTML yang rentan berubah:
1. Playwright membuka halaman pencarian dengan koordinat GPS Jakarta Pusat (konsisten dengan Klik Indomaret).
2. Listener `on_response()` mencegat respons JSON `200 OK` dari `gql.tokopedia.com/graphql/`.
3. Script memverifikasi `response.request.post_data` cocok dengan `current_keyword` untuk mencegah *cross-category bleed* (race condition saat XHR dari keyword lama datang terlambat).
4. Parser rekursif `walk(node)` mengekstrak seluruh objek produk bersarang, menduplikasi secara global lewat `seen_ids`, lalu mengekspor ke `.csv` dan `.xlsx` di `crawler/data/`.

---

## 2. Flow Diagram End-to-End

```text
+-------------------------------------------------------------------------+
| 1. ENTRYPOINT & KONFIGURASI (L10-31, L111-120, L196-197)                |
|    - Set OUTPUT_DIR  = crawler/data                                  |
|    - Set BASE_URL    = https://www.tokopedia.com                        |
|    - Set JAKARTA_GEO = (-6.175392, 106.827153)                          |
|    - Siapkan 9 SEARCH_TARGETS (3 Food, 3 Body Care, 3 Home Care)        |
|    - Inisialisasi results = [], seen_ids = set(), current_category/kw   |
+-------------------------------------------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| 2. INISIALISASI BROWSER PLAYWRIGHT (L122-131)                           |
|    - Launch Chromium (headless=False)                                   |
|    - Context: User-Agent Chrome 124, viewport 1366 x 850, locale id-ID  |
|    - Geolocation Jakarta Pusat + izin geolocation                       |
+-------------------------------------------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| 3. REGISTRASI EVENT LISTENER GRAPHQL (L133-150)                         |
|    page.on("response", on_response)                                     |
|    - Berjalan paralel setiap kali tab menerima HTTP response            |
+-------------------------------------------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| 4. LOOP 9 KEYWORD BRAND (L152-179)                                      |
|    a. Bangun URL: /search?q=<quote_plus(keyword)>&st=product            |
|    b. Set current_category = cat_name & current_keyword = keyword       |
|    c. page.goto(search_url, wait_until="domcontentloaded") + tunggu 4 s |
|    d. Cek blokir (HTTP 403/429/503 atau BLOCK_MARKERS di teks body):    |
|       +-- Terblokir ---> Log [BLOCKED] & break (fail-fast, no bypass)   |
|       +-- Aman      ---> Scroll mouse 2x ke bawah (2200 px, jeda 2 s)   |
|    e. Jeda 2 s antar keyword (L176-177) lalu reset current_category &   |
|       current_keyword jadi "" (L178-179) sebelum pindah ke keyword baru |
+-------------------------------------------------------------------------+
                                     |
            (Setiap response GraphQL selama langkah 4 memicu listener)
                                     v
+-------------------------------------------------------------------------+
| 5. FILTER ANTI-RACE-CONDITION & PARSING GRAPHQL (L34-108, L133-148)     |
|    3 Saringan di on_response():                                         |
|    - current_category aktif AND response.status == 200                  |
|    - "gql.tokopedia.com/graphql/" ada di response.url                   |
|    - current_keyword ada di unquote_plus(response.request.post_data)    |
|      (menolak XHR telat dari keyword sebelumnya!)                       |
|                                                                         |
|    Ekstraksi Rekursif di parse_products() -> walk(node) (L52-108):      |
|    - Telusuri JSON bersarang hingga ketemu dict yang punya name,        |
|      "shop", dan price                                                  |
|    - Normalisasi harga ke integer via _parse_price() (L34-40)           |
|    - Deduplikasi global lintas 9 keyword via seen_ids (L77-79)          |
|    - Hitung original_price & discount (L80-86)                          |
|    - Gabung shop.name + shop.city -> detail_produk (L87-88)             |
|    - Normalisasi URL via _normalize_url() (L43-49)                      |
|    - Append 9 kolom standar ke results                                  |
+-------------------------------------------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| 6. PENUTUPAN & EXPORT DATA (L181-193)                                   |
|    - browser.close()                                                    |
|    - Jika results kosong -> stop tanpa membuat file kosong              |
|    - Jika results terisi -> buat folder data/ -> export .csv & .xlsx    |
+-------------------------------------------------------------------------+
```

---

## 3. Breakdown Komponen & Baris Kode

| Komponen | Lokasi Baris | Peran |
|---|---|---|
| Konfigurasi & `SEARCH_TARGETS` | `L10-L31` | Path output `crawler/data`, koordinat Jakarta, daftar 9 pasangan `(kategori, keyword)`, dan `BLOCK_MARKERS`. |
| `_parse_price(val)` | `L34-L40` | Mengubah angka maupun string harga (`"Rp 27.500"`) menjadi integer murni (`27500`) memakai regex `\d+`. |
| `_normalize_url(raw_url)` | `L43-L49` | Mengubah URL relatif (`/unilever/...`) atau protocol-relative (`//...`) menjadi URL `https://...` utuh. |
| `parse_products(payload, category, seen_ids)` | `L52-L108` | Menelusuri JSON GraphQL secara rekursif (`walk`), menduplikasi global via `seen_ids`, dan memetakan 9 kolom standar. |
| `on_response(response)` | `L133-L150` | Mencegat response GraphQL `200 OK` dan memvalidasi kecocokan `current_keyword` pada `post_data`. |
| `scrape_tokopedia(...)` | `L111-L193` | Orkestrasi Playwright, loop 9 keyword dengan jeda sopan, deteksi blokir fail-fast, dan export CSV/XLSX. |

---

## 4. Skema Output (9 Kolom — Identik dengan Klik Indomaret)

| Kolom | Tipe | Sumber di GraphQL Tokopedia |
|---|---|---|
| `kategori` | `string` | Label kategori dari `SEARCH_TARGETS` (`Food`, `Body Care`, `Home Care`) |
| `nama_produk` | `string` | `node["name"]` |
| `price` | `int` | `price.number` / `price.text` / `priceInt` diparsing ke `int` |
| `original_price` | `int` | `price.original` / `originalPrice` (dijamin `>= price`) |
| `discount` | `string` | `discountPercentage` (ditambah `%`) atau dihitung otomatis dari selisih harga |
| `detail_produk` | `string` | Gabungan `shop.name` dan `shop.city` (contoh: `Unilever Official - Jakarta`) |
| `platform` | `string` | Nilai konstan `"Tokopedia"` |
| `url` | `string` | URL produk dinormalisasi menjadi `https://www.tokopedia.com/...` |
| `timestamp_crawling` | `string` | Waktu lokal saat parsing (`YYYY-MM-DD HH:MM:SS`) |

---

## 5. Proteksi Kualitas Data di Script Ini

1. **Anti Cross-Category Bleed (`L139-L141` & `L176-L179`):**
   Mencegah XHR scroll yang datang terlambat dari keyword lama ikut tercatat di kategori keyword berikutnya dengan mengecek `current_keyword` di `unquote_plus(response.request.post_data)` dan mereset state `current_category` setelah jeda.
2. **Deduplikasi Global (`L78-L79`, `L118`):**
   `seen_ids` tidak di-reset antar keyword, sehingga produk yang muncul di dua query berbeda hanya disimpan sekali.
3. **Fail-Fast saat Terblokir (`L164-L168`):**
   Jika muncul status `403`, `429`, `503`, atau teks challenge (`captcha`, `verify you are human`, `access denied`), loop langsung berhenti rapi dan tetap menyimpan data yang sudah terkumpul sebelumnya.
