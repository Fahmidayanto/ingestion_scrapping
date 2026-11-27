# Flow Scraping Klik Indomaret (`scrape_klikindomaret_api.py`)

Dokumentasi alur kerja script `crawler/src/scrape_klikindomaret_api.py` untuk mengambil data produk dari Klik Indomaret Xpress menggunakan Playwright **Network Interception**.

## 1. Prinsip Kerja Utama

Halaman Klik Indomaret Xpress dibangun sebagai aplikasi web modern (SPA) yang memuat daftar produk melalui request XHR/JSON di latar belakang.

Alih-alih membaca elemen HTML/CSS secara manual (DOM scraping yang rentan rusak saat tampilan berubah), script ini:
1. Membuka halaman kategori memakai browser Chromium via Playwright.
2. Mencegat langsung respons HTTP berformat JSON dari endpoint API internal `catalog-xpress/api/webapp/`.
3. Memetakan field JSON menjadi 9 kolom standar, melakukan deduplikasi di memori, lalu menyimpan hasilnya ke `.csv` dan `.xlsx` di folder `crawler/data/`.

---

## 2. Flow Diagram End-to-End

```text
+-------------------------------------------------------------------------+
| 1. ENTRYPOINT & KONFIGURASI (L8-21, L86-95, L161-162)                   |
|    - Set OUTPUT_DIR = crawler/data                                   |
|    - Set BASE_URL   = https://www.klikindomaret.com                     |
|    - Pilih target kategori (default: "Makanan")                         |
|    - Inisialisasi results = [] dan seen_ids = set()                     |
+-------------------------------------------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| 2. INISIALISASI BROWSER PLAYWRIGHT (L97-105)                            |
|    - Launch Chromium (headless=False)                                   |
|    - Context: User-Agent Chrome 124, viewport 1280 x 800                |
|    - Geolocation Jakarta Pusat (-6.175392, 106.827153)                  |
|      -> Server Klik Indomaret otomatis mengunci storeCode Jakarta       |
+-------------------------------------------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| 3. REGISTRASI EVENT LISTENER NETWORK (L107-120)                         |
|    page.on("response", on_response)                                     |
|    - Berjalan paralel di latar belakang setiap ada HTTP response masuk  |
+-------------------------------------------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| 4. NAVIGASI & TRIGGER API PER KATEGORI (L122-144)                       |
|    a. Reset seen_ids.clear() untuk kategori aktif                       |
|    b. page.goto(cat_url, wait_until="domcontentloaded", timeout=60000)  |
|    c. Evaluasi HTTP Status:                                             |
|       +-- status == 403 ---> Log [BLOCKED] & break (fail-fast, no retry)|
|       +-- status == 200 ---> Tunggu 4 s -> tutup modal jika terlihat    |
|    d. Scroll mouse ke bawah 5x (2500 px per scroll, jeda 2 s)           |
|       -> Memicu lazy-load / XHR produk tambahan dari backend            |
+-------------------------------------------------------------------------+
                                     |
            (Setiap response masuk selama langkah 4 memicu listener)
                                     v
+-------------------------------------------------------------------------+
| 5. INTERCEPT & PARSING JSON (L24-83, L107-118)                          |
|    Filter di on_response():                                             |
|    - current_category aktif AND response.status == 200                  |
|    - "catalog-xpress/api/webapp/" ada di response.url                   |
|                                                                         |
|    Ekstraksi Array di _iter_product_nodes() (L24-32):                   |
|    - Ambil list node dari payload["data"]["content"|"products"|"items"] |
|                                                                         |
|    Transform & Dedup di parse_products() (L35-83):                      |
|    - Skip node jika nama atau price kosong                              |
|    - Cek key unik (productId / plu / name) terhadap seen_ids            |
|    - Harga aktif = finalPrice (fallback ke price)                       |
|    - Harga asli  = price (jika >= harga aktif, else = harga aktif)      |
|    - Diskon      = discountText (atau hitung persen jika orig > price)  |
|    - Detail      = descriptionList[0].content / description / brand /uom|
|    - URL produk  = https://www.klikindomaret.com/xpress/<permalink>     |
|    - Append dictionary 9 kolom ke results                               |
+-------------------------------------------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| 6. PENUTUPAN & EXPORT HASIL (L146-158)                                  |
|    - browser.close()                                                    |
|    - Jika results kosong -> stop tanpa menulis file kosong              |
|    - Jika results terisi -> buat folder crawler/data/ jika belum ada |
|    - Export klikindomaret_api_YYYYMMDD_HHMMSS.csv (utf-8-sig) & .xlsx   |
+-------------------------------------------------------------------------+
```

---

## 3. Breakdown Komponen & Baris Kode

| Komponen | Lokasi Baris | Peran |
|---|---|---|
| `OUTPUT_DIR`, `BASE_URL`, `CATEGORIES` | `L8-L21` | Menyimpan path output (`crawler/data`) dan peta URL kategori Xpress. |
| `_iter_product_nodes(payload)` | `L24-L32` | Mengambil list mentah produk dari struktur `payload["data"]`. |
| `parse_products(payload, category_name, seen_ids)` | `L35-L83` | Validasi minimal (`name`, `price`), deduplikasi `seen_ids`, kalkulasi diskon, normalisasi deskripsi & URL. |
| `scrape_klikindomaret_api(...)` | `L86-L158` | Orkestrasi Playwright browser, geolocation, listener `on_response`, navigasi fail-fast `403`, scroll, dan export. |
| `on_response(response)` | `L107-L120` | Callback event network untuk mencegat JSON `200 OK` dari `catalog-xpress/api/webapp/`. |

---

## 4. Skema Output (9 Kolom)

| Kolom | Tipe | Sumber di JSON Klik Indomaret |
|---|---|---|
| `kategori` | `string` | Nama kategori dari konfigurasi `targets` (misal `Makanan`) |
| `nama_produk` | `string` | `productName` atau `name` |
| `price` | `int` | `finalPrice` jika ada, fallback ke `price` |
| `original_price` | `int` | `price` (dijamin `>= price` aktif) |
| `discount` | `string` | `discountText` atau dihitung `round(((orig - price) / orig) * 100)%` |
| `detail_produk` | `string` | `descriptionList[0].content` -> `description` -> `brandName` -> `uom` -> `"N/A"` |
| `platform` | `string` | Nilai konstan `"Klik Indomaret"` |
| `url` | `string` | `https://www.klikindomaret.com/xpress/<permalink>` |
| `timestamp_crawling` | `string` | Waktu lokal saat parsing (`YYYY-MM-DD HH:MM:SS`) |

---

## 5. Penanganan Edge Case & Keterbatasan Saat Ini

1. **Anti-Bot / Cloudflare `403 Forbidden`:**
   Navigasi cepat lintas banyak kategori dalam satu sesi memicu `403 Forbidden`. Script menerapkan **fail-fast** (`break` saat `status == 403`) tanpa mencoba bypass. Oleh karena itu default run dibatasi 1 kategori (`Makanan`) per eksekusi.
2. **Konsistensi Wilayah (Geolocation):**
   Browser diberi koordinat Jakarta Pusat (`-6.175392, 106.827153`) sehingga stok dan harga terkunci konsisten ke wilayah Jakarta (`storeCode=TJKT`).
3. **File Kosong Dicegah:**
   Jika tidak ada produk yang tertangkap (`results` kosong), script keluar rapi tanpa menghasilkan file `.csv` / `.xlsx` kosong.
4. **Cakupan Nested JSON (`_iter_product_nodes`):**
   Versi saat ini hanya membaca 1 level di bawah `payload["data"]` (`content`, `products`, `items`), sehingga pada pengujian terakhir menangkap `20` produk (sedangkan struktur nested tambahan `+62` produk perlu pencarian rekursif singkat jika ingin menarik seluruh `82` produk per halaman kategori).
