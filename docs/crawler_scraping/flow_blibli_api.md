# Flow Scraping Blibli (`scrape_blibli_api.py`)

Dokumentasi alur kerja script `crawler/src/scrape_blibli_api.py` untuk menguji pengambilan data katalog Blibli menggunakan Playwright **Backend JSON Interception** dengan deteksi blokir anti-bot **fail-fast** (tanpa bypass).

## 1. Prinsip Kerja Utama

Saat halaman katalog Blibli dibuka oleh browser normal, daftar produk dimuat melalui API internal di bawah path `https://www.blibli.com/backend/...` dengan struktur JSON `data.products`.

Script ini bekerja dengan pola yang konsisten dengan Klik Indomaret dan Tokopedia:
1. Membuka halaman kategori memakai Playwright (`headless=False`) dengan koordinat GPS Jakarta Pusat (`JAKARTA_GEO`).
2. Mencegat respons JSON `200 OK` dari `blibli.com/backend/` lewat `page.on("response", on_response)`.
3. Memeriksa secara eksplisit teks proteksi anti-bot (`BLOCK_MARKERS`, termasuk `"ada aktivitas yang tidak biasa"`). Jika terdeteksi, script langsung berhenti rapi (**fail-fast**) tanpa mencoba bypass dan tanpa membuat file output kosong.
4. Jika data produk berhasil tertangkap, parser memetakannya ke 9 kolom standar yang identik dengan Klik Indomaret & Tokopedia lalu mengekspor ke `.csv` dan `.xlsx` di `crawler/data/`.

---

## 2. Flow Diagram End-to-End

```text
+-------------------------------------------------------------------------+
| 1. ENTRYPOINT & KONFIGURASI (L9-24, L104-113, L179-180)                 |
|    - Set OUTPUT_DIR    = crawler/data                                |
|    - Set BASE_URL      = https://www.blibli.com                         |
|    - Set JAKARTA_GEO   = (-6.175392, 106.827153)                        |
|    - Set CATEGORIES    = {"Sembako & Bumbu Masak": .../MA-1000160}      |
|    - Set BLOCK_MARKERS = ("ada aktivitas yang tidak biasa", "captcha"..) |
|    - Inisialisasi results = [], seen_ids = set(), current_category = "" |
+-------------------------------------------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| 2. INISIALISASI BROWSER PLAYWRIGHT (L115-124)                           |
|    - Launch Chromium (headless=False)                                   |
|    - Context: User-Agent Chrome 124, viewport 1366 x 850, locale id-ID  |
|    - Geolocation Jakarta Pusat + izin geolocation                       |
+-------------------------------------------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| 3. REGISTRASI EVENT LISTENER BACKEND API (L126-139)                     |
|    page.on("response", on_response)                                     |
|    - Aktif di latar belakang untuk setiap HTTP response yang masuk      |
+-------------------------------------------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| 4. NAVIGASI, DETEKSI BLOKIR & SCROLL PER KATEGORI (L141-162)            |
|    a. Set current_category = cat_name & reset seen_ids.clear()          |
|    b. page.goto(cat_url, wait_until="domcontentloaded", timeout=45000)  |
|    c. Tunggu 4 s (page.wait_for_timeout(4000))                          |
|    d. Cek status HTTP (403/429/503) & BLOCK_MARKERS pada teks body:     |
|       +-- Terblokir ---> Log [BLOCKED] & break (fail-fast, no bypass)   |
|       +-- Lolos     ---> Scroll mouse 5x ke bawah (2200 px, jeda 2 s)   |
+-------------------------------------------------------------------------+
                                     |
            (Setiap response backend selama langkah 4 memicu listener)
                                     v
+-------------------------------------------------------------------------+
| 5. FILTER & PARSING JSON DI on_response -> parse_products (L27-101)     |
|    Filter di on_response():                                             |
|    - current_category aktif AND response.status == 200                  |
|    - "blibli.com/backend/" ada di response.url                          |
|                                                                         |
|    Extract & Transform di parse_products() (L45-101):                   |
|    - Ambil list produk dari payload["data"]["products"] (L46-49)        |
|    - Parsing harga aktif (minPrice/offerPrice/priceDisplay) ke int      |
|    - Deduplikasi via seen_ids (id / itemSku / sku / name)               |
|    - Parsing harga coret (strikeThroughPriceDisplay/listPrice/maxPrice) |
|    - Normalisasi diskon ke format "XX%" (atau hitung otomatis)          |
|    - Ambil detail_produk (brand / merchantName / location)              |
|    - Normalisasi URL produk -> https://www.blibli.com/...               |
|    - Append 9 kolom standar ke results                                  |
+-------------------------------------------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
| 6. PENUTUPAN & EXPORT HASIL (L164-176)                                  |
|    - browser.close()                                                    |
|    - Jika results kosong -> stop tanpa membuat file kosong (return None)|
|    - Jika results terisi -> buat folder data/ -> export .csv & .xlsx    |
+-------------------------------------------------------------------------+
```

---

## 3. Breakdown Komponen & Baris Kode

| Komponen | Lokasi Baris | Peran |
|---|---|---|
| Konfigurasi, `CATEGORIES`, `BLOCK_MARKERS` | `L9-L24` | Path output `crawler/data`, koordinat Jakarta, URL kategori Blibli, dan daftar teks deteksi blokir. |
| `_parse_price(val)` | `L27-L33` | Mengubah angka atau string harga (`"Rp12.500"`) menjadi integer murni (`12500`) lewat regex `\d+`. |
| `_normalize_url(raw_url)` | `L36-L42` | Memastikan URL produk selalu lengkap dengan prefix `https://www.blibli.com/`. |
| `parse_products(payload, category, seen_ids)` | `L45-L101` | Membaca `data.products`, memvalidasi `name` & `price`, menduplikasi `seen_ids`, dan memetakan 9 kolom output. |
| `on_response(response)` | `L126-L139` | Callback network yang mencegat JSON `200 OK` dari `blibli.com/backend/`. |
| `scrape_blibli(...)` | `L104-L176` | Orkestrasi Playwright, deteksi blokir fail-fast, scroll lazy-load, dan export CSV/XLSX. |

---

## 4. Skema Output (9 Kolom — Identik Lintas Platform)

| Kolom | Tipe | Sumber di JSON Blibli |
|---|---|---|
| `kategori` | `string` | Nama kategori dari `targets` (misal `"Sembako & Bumbu Masak"`) |
| `nama_produk` | `string` | `node["name"]` |
| `price` | `int` | `price.minPrice` -> `price.offerPrice` -> `price.priceDisplay` -> `node.price` |
| `original_price` | `int` | `price.strikeThroughPriceDisplay` -> `price.listPrice` -> `price.maxPrice` (dijamin `>= price`) |
| `discount` | `string` | `price.discount` / `discountPercentage` (dengan `%`) atau dihitung otomatis |
| `detail_produk` | `string` | `brand` -> `merchantName` -> `location` -> `"N/A"` |
| `platform` | `string` | Nilai konstan `"Blibli"` |
| `url` | `string` | `https://www.blibli.com/<url>` |
| `timestamp_crawling` | `string` | Waktu lokal saat parsing (`YYYY-MM-DD HH:MM:SS`) |

---

## 5. Status Pengujian Nyata & Strategi Fallback (Sesuai Take-Home Test)

1. **Bukti Blokir Anti-Bot Blibli:**
   Pada pengujian live terhadap `https://www.blibli.com/c2/sembako-bumbu-masak/MA-1000160`, server mengembalikan HTTP `200 OK` tetapi isi halamannya adalah tantangan anti-bot:
   *"Ada aktivitas yang tidak biasa. Coba lagi nanti, ya. Kalau belum bisa, coba hubungi BlibliCare lalu sampaikan IP address-mu dan kode referensi ini."* (`Kode referensi: a6095406ab00`).
2. **Keputusan Desain (Tanpa Bypass):**
   Script menandai frasa `"ada aktivitas yang tidak biasa"` pada `BLOCK_MARKERS` (`L18`) sehingga langsung berhenti rapi (`[BLOCKED]`) dan tidak menghasilkan file kosong (`L166-L168`).
3. **Kepatuhan Terhadap Brief Take-Home Test:**
   Dokumen *Take-Home Test Full-Stack Data Engineer* menyatakan kandidat disarankan live crawl `1-2` situs (sudah terpenuhi oleh **Klik Indomaret** dan **Tokopedia**) dan menggunakan **sample dataset fallback** terdokumentasi untuk platform yang menerapkan proteksi anti-bot seperti Blibli.
