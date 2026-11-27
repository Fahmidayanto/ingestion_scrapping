# Penjelasan Line-by-Line: `scrape_blibli_api.py`

Dokumen ini membedah **setiap baris (Baris 1 sampai Baris 180)** dari `crawler/src/scrape_blibli_api.py` menggunakan bahasa sehari-hari, penjelasan detail setiap istilah teknis, serta **hubungan antar baris** (variabel, fungsi, dan alur eksekusi).

---

## Peta Relasi Antar-Baris (Urutan Eksekusi Nyata)

```text
L1-L24   : Import library & definisi konstanta (OUTPUT_DIR, BASE_URL, JAKARTA_GEO, CATEGORIES, BLOCK_MARKERS)
   |
   v
L179-180 : Entrypoint -> panggil scrape_blibli() [L104]
   |
   v
L104-124 : Siapkan penampung (results, seen_ids, current_category) & nyalakan Chromium + GPS Jakarta
   |
   v
L126-139 : Pasang listener on_response() ke page.on("response", ...) [L139]
   |
   v
L141-162 : Loop kategori -> buka URL [L147] -> tunggu 4 s [L150] -> cek HTTP & BLOCK_MARKERS [L152-156]
   |         +-- Jika terblokir ("ada aktivitas yang tidak biasa", 403/429/503) -> break ke L164
   |         +-- Jika lolos -> scroll 5x [L158-160]
   |             (Setiap response blibli.com/backend/ selama L147 & L159 memicu L126!)
   +------> L126-137 : on_response() filter URL backend -> panggil parse_products() [L132 -> L45]
   |                     |
   |                     +---> L45-L101 : parse_products() baca data.products [L46-49]
   |                                      -> _parse_price() [L27], _normalize_url() [L36]
   |                                      -> dedup via seen_ids [L69-71] -> return ke L132 -> L134
   v
L164-176 : Tutup browser [L164] -> cek results kosong [L166] -> simpan CSV & XLSX jika ada data [L170-176]
```

---

## Bedah Lengkap Setiap Baris (L1 - L180)

### Bagian 1: Import Library & Konstanta Global (L1 - L24)

| Baris | Kode | Penjelasan (Bahasa Manusia + Istilah Teknis) | Hubungan ke Baris Lain |
|---|---|---|---|
| **L1** | `import re` | Memuat modul bawaan Python **Regular Expression** (`re`) untuk mengambil digit angka dari string harga Blibli seperti `"Rp12.500"`. | Dipakai di **L32** (`re.findall`). |
| **L2** | `import time` | Memuat modul `time` untuk jeda antar scroll (`sleep`). | Dipakai di **L160**. |
| **L3** | `from datetime import datetime` | Mengambil class `datetime` untuk mencatat waktu crawling dan nama file bertanggal. | Dipakai di **L52** & **L171**. |
| **L4** | `from pathlib import Path` | Mengambil class `Path` untuk pengelolaan alamat folder/file lintas sistem operasi. | Dipakai di **L9** & **L108**. |
| **L5** | *(baris kosong)* | Pemisah standar PEP 8 antara import bawaan Python dan library pihak ketiga. | - |
| **L6** | `import pandas as pd` | Memuat library `pandas` (tabel DataFrame) untuk mengekspor hasil ke CSV dan Excel. | Dipakai di **L172-L174**. |
| **L7** | `from playwright.sync_api import sync_playwright` | Mengambil Playwright versi **synchronous** untuk mengendalikan browser Chromium. | Dipakai di **L115**. |
| **L8** | *(baris kosong)* | Pemisah blok import dan konstanta. | - |
| **L9** | `OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data"` | Menentukan folder output secara dinamis: naik 2 tingkat dari `crawler/src/scrape_blibli_api.py` lalu menuju `crawler/data`. | Dipakai di **L170** & **L171**. |
| **L10** | `BASE_URL = "https://www.blibli.com"` | Konstanta domain utama Blibli agar tidak ditulis berulang. | Dipakai di **L14** & **L42**. |
| **L11** | `JAKARTA_GEO = {"latitude": -6.175392, "longitude": 106.827153}` | Koordinat GPS Jakarta Pusat, diseragamkan dengan Klik Indomaret dan Tokopedia agar perbandingan harga konsisten dari lokasi yang sama. | Dipakai di **L121**. |
| **L12** | *(baris kosong)* | Pemisah visual sebelum `CATEGORIES`. | - |
| **L13** | `CATEGORIES = {` | Membuka dictionary pemetaan nama kategori ke URL katalog Blibli. | Dipakai sebagai default di **L110**. |
| **L14** | `"Sembako & Bumbu Masak": f"{BASE_URL}/c2/sembako-bumbu-masak/MA-1000160",` | URL kategori Sembako & Bumbu Masak Blibli memakai f-string `{BASE_URL}`. | Memakai **L10** (`BASE_URL`); di-loop di **L141**. |
| **L15** | `}` | Menutup dictionary `CATEGORIES`. | Penutup **L13**. |
| **L16** | *(baris kosong)* | Pemisah visual sebelum `BLOCK_MARKERS`. | - |
| **L17** | `BLOCK_MARKERS = (` | Membuka tuple teks penanda halaman proteksi anti-bot untuk deteksi **fail-fast**. | Dicek di **L153**. |
| **L18** | `"ada aktivitas yang tidak biasa",` | Pesan blokir spesifik yang muncul pada pengujian nyata halaman anti-bot Blibli (*BlibliCare*). | Dicek di **L153**. |
| **L19** | `"verify you are human",` | Frasa umum halaman tantangan verifikasi manusia. | Dicek di **L153**. |
| **L20** | `"just a moment",` | Frasa umum halaman tunggu Cloudflare. | Dicek di **L153**. |
| **L21** | `"access denied",` | Frasa umum penolakan WAF/Akamai. | Dicek di **L153**. |
| **L22** | `"captcha",` | Frasa penanda tantangan CAPTCHA. | Dicek di **L153**. |
| **L23** | `"akamai",` | Penanda proteksi WAF Akamai (sering dipakai e-commerce besar). | Dicek di **L153**. |
| **L24** | `)` | Menutup tuple `BLOCK_MARKERS`. | Penutup **L17**. |
| **L25-L26** | *(2 baris kosong)* | Pemisah PEP 8 sebelum fungsi helper. | - |

---

### Bagian 2: Helper Normalisasi Harga & URL (L27 - L43)

| Baris | Kode | Penjelasan (Bahasa Manusia + Istilah Teknis) | Hubungan ke Baris Lain |
|---|---|---|---|
| **L27** | `def _parse_price(val) -> int | None:` | Fungsi helper internal untuk mengubah berbagai format harga Blibli (integer `minPrice` maupun string `"Rp12.500"` dari `priceDisplay` / `strikeThroughPriceDisplay`) menjadi bilangan bulat (`int`) Rupiah murni. | Dipanggil di **L59** dan **L73**. |
| **L28** | `if val is None or isinstance(val, bool):` | Guard defensif menolak `None` dan boolean (`True`/`False` di Python turunan `int`). | Guard awal **L27**. |
| **L29** | `return None` | Kembalikan `None` jika nilai kosong atau boolean. | Keluar dari **L27**. |
| **L30** | `if isinstance(val, (int, float)):` | Jika nilai sudah berupa angka numerik langsung dari JSON API. | Memeriksa `val` dari **L27**. |
| **L31** | `return int(round(val)) if val > 0 else None` | Bulatkan ke `int` selama `> 0`; nilai `<= 0` dianggap tidak valid (`None`). | Keluar dari **L27**. |
| **L32** | `digits = "".join(re.findall(r"\d+", str(val)))` | Ekstrak semua deret angka menggunakan regex `\d+` lalu gabungkan tanpa pemisah (misal `"Rp 12.500"` -> `"12500"`). | Memakai `re` (**L1**); dipakai di **L33**. |
| **L33** | `return int(digits) if digits else None` | Konversi ke `int` jika ada digit ditemukan, else `None`. | Keluar dari **L27**. |
| **L34-L35** | *(2 baris kosong)* | Pemisah PEP 8 antar fungsi. | - |
| **L36** | `def _normalize_url(raw_url: str | None) -> str:` | Fungsi helper internal untuk memastikan URL produk Blibli selalu berbentuk URL absolut `https://...`. | Dipanggil di **L97**. |
| **L37** | `if not raw_url:` | Jika URL kosong atau `None`. | Guard awal **L36**. |
| **L38** | `return ""` | Kembalikan string kosong. | Keluar dari **L36**. |
| **L39** | `text = str(raw_url).strip()` | Ubah ke teks dan buang spasi di tepi. | Dipakai di **L40-L42**. |
| **L40** | `if text.startswith("http"):` | Jika sudah URL penuh (`http://` atau `https://`). | Memeriksa **L39**. |
| **L41** | `return text` | Kembalikan apa adanya. | Keluar dari **L36**. |
| **L42** | `return f"https:{text}" if text.startswith("//") else f"{BASE_URL}/{text.lstrip('/')}"` | Tambahkan `https:` untuk URL `//...`, atau gabungkan `BASE_URL` untuk path relatif seperti `/p/royco-220g`. | Memakai **L10** (`BASE_URL`) dan **L39**. |
| **L43-L44** | *(2 baris kosong)* | Pemisah PEP 8 antar fungsi. | - |

---

### Bagian 3: Parser JSON Katalog Blibli — `parse_products` (L45 - L101)

| Baris | Kode | Penjelasan (Bahasa Manusia + Istilah Teknis) | Hubungan ke Baris Lain |
|---|---|---|---|
| **L45** | `def parse_products(payload, category: str, seen_ids: set[str]) -> list[dict]:` | Mengubah JSON mentah dari endpoint `blibli.com/backend/` menjadi daftar baris produk 9 kolom standar. | Dipanggil oleh `on_response()` di **L132**; menerima `seen_ids` dari **L112**. |
| **L46** | `data = payload.get("data") if isinstance(payload, dict) else None` | Mengambil pembungkus `"data"` secara aman jika `payload` adalah dict JSON. | Dicek di **L47**. |
| **L47** | `items = data.get("products") if isinstance(data, dict) else None` | Mengambil array `"products"` di bawah `data` (struktur standar API pencarian/kategori Blibli). | Memakai **L46**; dicek di **L48** & di-loop di **L54**. |
| **L48** | `if not isinstance(items, list):` | Guard: jika respons backend tersebut bukan daftar produk (misal JSON konfigurasi/filter), tidak perlu diproses. | Memeriksa **L47**. |
| **L49** | `return []` | Kembalikan list kosong dengan aman. | Keluar dari **L45** kembali ke **L132**. |
| **L50** | *(baris kosong)* | Pemisah sebelum inisialisasi penampung. | - |
| **L51** | `rows: list[dict] = []` | List sementara untuk menyimpan produk valid dari respons ini. | Diisi di **L88-L100**, dikembalikan di **L101**. |
| **L52** | `crawled_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")` | Stempel waktu lokal pengambilan data. | Memakai **L3** (`datetime`); disimpan di **L98**. |
| **L53** | *(baris kosong)* | Pemisah sebelum loop produk. | - |
| **L54** | `for node in items:` | Mengulang satu per satu setiap objek produk di `data.products`. | Memakai **L47**; `node` diproses di **L55-L100**. |
| **L55** | `if not isinstance(node, dict):` | Memastikan elemen adalah objek JSON (`dict`). | Memeriksa **L54**. |
| **L56** | `continue` | Lewati elemen yang bukan dict. | Melompat kembali ke **L54**. |
| **L57** | `name = node.get("name")` | Mengambil nama produk dari field `"name"`. | Dicek di **L65**, dipakai di **L68** & **L91**. |
| **L58** | `price_obj = node.get("price") if isinstance(node.get("price"), dict) else {}` | Di Blibli, `"price"` umumnya berupa objek dict berisi `minPrice`, `priceDisplay`, `strikeThroughPriceDisplay`, `discount`; jika bukan dict, default `{}` agar aman di-`.get()`. | Dipakai di **L60-L62**, **L74-L76**, **L79**. |
| **L59** | `price = _parse_price(` | Memulai ekstraksi harga aktif melalui `_parse_price()` dengan 4 level fallback. | Memanggil **L27-L33**; hasilnya dicek di **L65**, dipakai di **L78**, **L83**, **L92**. |
| **L60** | `price_obj.get("minPrice")` | Prioritas 1: `minPrice` (harga numerik terendah/aktif di Blibli). | Bagian **L59**. |
| **L61** | `or price_obj.get("offerPrice")` | Prioritas 2: `offerPrice` (harga penawaran). | Bagian **L59**. |
| **L62** | `or price_obj.get("priceDisplay")` | Prioritas 3: `priceDisplay` (teks tampilan seperti `"Rp10.000"`). | Bagian **L59**. |
| **L63** | `or node.get("price")` | Prioritas 4: langsung field `node.price` bila berbentuk angka/string datar. | Bagian **L59**. |
| **L64** | `)` | Menutup pemanggilan `_parse_price(...)`. | Penutup **L59**. |
| **L65** | `if not name or not price:` | Validasi wajib: skip item jika nama kosong atau harga tidak valid (`None`). | Memeriksa **L57** & **L59**. |
| **L66** | `continue` | Lewati item tidak valid. | Melompat kembali ke **L54**. |
| **L67** | *(baris kosong)* | Pemisah menuju blok deduplikasi. | - |
| **L68** | `key = str(node.get("id") or node.get("itemSku") or node.get("sku") or name)` | Membuat pengenal unik produk: utamakan `id`, lalu `itemSku` (SKU spesifik varian Blibli), lalu `sku`, terakhir `name`. | Dicek di **L69** & disimpan di **L71**. |
| **L69** | `if key in seen_ids:` | Mengecek apakah produk ini sudah tercatat sebelumnya di kategori ini. | Memakai **L68** & **L112** (`seen_ids`). |
| **L70** | `continue` | Lewati jika duplikat. | Melompat kembali ke **L54**. |
| **L71** | `seen_ids.add(key)` | Tambahkan `key` ke `seen_ids` (*in-place mutation* pada set milik **L112**). | Mengubah **L112**. |
| **L72** | *(baris kosong)* | Pemisah menuju blok harga coret & diskon. | - |
| **L73** | `orig = _parse_price(` | Memulai ekstraksi harga coret/asli dengan 3 kandidat field Blibli. | Memanggil **L27-L33**; dinormalisasi di **L78**. |
| **L74** | `price_obj.get("strikeThroughPriceDisplay")` | Prioritas 1: teks harga coret Blibli (misal `"Rp12.500"`). | Bagian **L73**. |
| **L75** | `or price_obj.get("listPrice")` | Prioritas 2: harga daftar normal. | Bagian **L73**. |
| **L76** | `or price_obj.get("maxPrice")` | Prioritas 3: harga maksimum varian. | Bagian **L73**. |
| **L77** | `)` | Menutup pemanggilan `_parse_price(...)`. | Penutup **L73**. |
| **L78** | `orig = orig if orig and orig >= price else price` | Memastikan `original_price` selalu terisi dan tidak pernah lebih rendah dari harga aktif (`price`). | Memakai **L73** & **L59**; dipakai di **L83** & **L93**. |
| **L79** | `disc_raw = price_obj.get("discount") or node.get("discountPercentage")` | Mengambil angka/teks diskon dari `price.discount` atau fallback `discountPercentage`. | Dipakai di **L81-L82**. |
| **L80** | `discount = (` | Memulai normalisasi teks diskon ke format konsisten `"XX%"`. | Berlanjut ke **L81-L85**; disimpan di **L94**. |
| **L81** | `f"{disc_raw}%" if disc_raw not in (None, "", 0, "0") and not str(disc_raw).endswith("%")` | Jika angka diskon tidak kosong dan belum memiliki `%` (misal `20`), tambahkan `%` -> `"20%"`. | Memakai **L79**. |
| **L82** | `else (str(disc_raw) if disc_raw not in (None, "", 0, "0") else (` | Jika sudah mengandung `%`, langsung pakai; jika kosong, hitung manual di **L83**. | Fallback **L81**. |
| **L83** | `f"{round(((orig - price) / orig) * 100)}%" if orig > price else "0%"` | Rumus persentase diskon cadangan berdasarkan selisih `orig` dan `price`, atau `"0%"`. | Memakai **L78** & **L59**. |
| **L84** | `))` | Menutup ekspresi ternary bersarang **L82-L83**. | Penutup **L82**. |
| **L85** | `)` | Menutup ekspresi `discount`. | Penutup **L80**. |
| **L86** | *(baris kosong)* | Pemisah menuju blok detail & penyusunan row. | - |
| **L87** | `detail = node.get("brand") or node.get("merchantName") or node.get("location") or "N/A"` | Fallback informasi pelengkap produk: utamakan merek (`brand`), lalu nama toko (`merchantName`), lalu `location`, terakhir `"N/A"`. | Dibersihkan & disimpan di **L95**. |
| **L88** | `rows.append(` | Menambahkan 1 baris produk ke list `rows`. | Mengisi **L51**. |
| **L89** | `{` | Membuka dictionary 9 kolom standar. | Penutup di **L99**. |
| **L90** | `"kategori": category,` | Kolom 1: nama kategori. | Berasal dari **L45** (dikirim dari **L132 / L143**). |
| **L91** | `"nama_produk": str(name).strip(),` | Kolom 2: nama produk bersih dari spasi pinggir. | Berasal dari **L57**. |
| **L92** | `"price": price,` | Kolom 3: harga aktif integer Rupiah. | Berasal dari **L59-L64**. |
| **L93** | `"original_price": orig,` | Kolom 4: harga asli/coret integer Rupiah. | Berasal dari **L78**. |
| **L94** | `"discount": discount,` | Kolom 5: teks diskon (`"0%"`, `"20%"`, dst.). | Berasal dari **L80-L85**. |
| **L95** | `"detail_produk": str(detail).replace("\n", " ").strip(),` | Kolom 6: detail merek/merchant bersih dari newline. | Berasal dari **L87**. |
| **L96** | `"platform": "Blibli",` | Kolom 7: label platform sumber data. | Nilai konstan string. |
| **L97** | `"url": _normalize_url(node.get("url")),` | Kolom 8: URL produk absolut Blibli. | Memanggil **L36-L42**. |
| **L98** | `"timestamp_crawling": crawled_at,` | Kolom 9: waktu crawling. | Berasal dari **L52**. |
| **L99** | `}` | Menutup dictionary 1 baris produk. | Penutup **L89**. |
| **L100** | `)` | Menutup `rows.append(...)`. | Penutup **L88**. |
| **L101** | `return rows` | Mengembalikan list produk valid dari 1 respons backend Blibli. | Diterima oleh `items` di **L132**. |
| **L102-L103** | *(2 baris kosong)* | Pemisah PEP 8 antar fungsi. | - |

---

### Bagian 4: Fungsi Utama Crawler & Deteksi Blokir — `scrape_blibli` (L104 - L180)

| Baris | Kode | Penjelasan (Bahasa Manusia + Istilah Teknis) | Hubungan ke Baris Lain |
|---|---|---|---|
| **L104** | `def scrape_blibli(` | Mendefinisikan fungsi orkestrator utama crawler Blibli. | Dipanggil oleh entrypoint di **L180**. |
| **L105** | `categories: dict[str, str] | None = None,` | Parameter opsional daftar kategori custom; jika `None`, memakai default `CATEGORIES`. | Dipakai di **L110**. |
| **L106** | `scroll_times: int = 5,` | Jumlah scroll untuk memuat produk tambahan (*lazy load*), default `5` kali. | Dipakai di loop **L158**. |
| **L107** | `headless: bool = False,` | Menampilkan jendela Chromium di layar (`False`) atau tersembunyi (`True`). | Dipakai di **L116**. |
| **L108** | `) -> Path | None:` | Mengembalikan path dasar file hasil jika ada produk, atau `None` jika `0` produk / terblokir. | Sesuai **L168** & **L176**. |
| **L109** | `# ponytail: Blibli enforces anti-bot blocking on automated sessions; fail fast and use sample fallback per brief` | Catatan keputusan desain: menjelaskan bahwa Blibli memblokir sesi otomatis sehingga script didesain **fail-fast** dan memakai *sample dataset* fallback sesuai aturan Take-Home Test. | Menjelaskan desain **L152-L156** & **L166-L168**. |
| **L110** | `targets = categories or CATEGORIES` | Memilih dictionary kategori kustom atau default `CATEGORIES`. | Memakai **L13-L15** & **L105**; di-loop di **L141**. |
| **L111** | `results: list[dict] = []` | Wadah penampung seluruh baris produk yang berhasil ditangkap. | Diisi di **L134**, dicek di **L166**, diubah ke DataFrame di **L172**. |
| **L112** | `seen_ids: set[str] = set()` | Set pelacak ID unik produk untuk mencegah duplikasi dalam kategori. | Di-reset di **L144**, dikirim ke `parse_products` di **L132**, dicek & diisi di **L69-L71**. |
| **L113** | `current_category = ""` | State kategori yang sedang dibuka agar callback `on_response()` tahu label kategorinya. | Dibaca di **L127** & **L132**; diubah di **L143**. |
| **L114** | *(baris kosong)* | Pemisah sebelum blok `with` Playwright. | - |
| **L115** | `with sync_playwright() as p:` | Menyalakan Playwright dengan context manager (`with`) agar driver browser otomatis bersih saat keluar blok. | Memakai **L7**; `p` dipakai di **L116**. |
| **L116** | `browser = p.chromium.launch(headless=headless)` | Meluncurkan aplikasi browser Chromium. | Memakai **L115** & **L107**; dipakai di **L117**, ditutup di **L164**. |
| **L117** | `context = browser.new_context(` | Membuat profil sesi browser bersih (terisolasi tanpa cookie lama). | Memakai **L116**; dipakai di **L124**. |
| **L118** | `user_agent="Mozilla/5.0 ... Chrome/124.0.0.0 Safari/537.36",` | Menyetel identitas HTTP User-Agent Chrome 124 Windows. | Bagian **L117**. |
| **L119** | `viewport={"width": 1366, "height": 850},` | Menyetel resolusi tampilan desktop `1366 x 850` piksel. | Bagian **L117**. |
| **L120** | `locale="id-ID",` | Menyetel bahasa & format lokal Indonesia. | Bagian **L117**. |
| **L121** | `geolocation=JAKARTA_GEO,` | Menyetel koordinat GPS Jakarta Pusat agar konsisten dengan Klik Indomaret & Tokopedia. | Memakai **L11**; diaktifkan oleh **L122**. |
| **L122** | `permissions=["geolocation"],` | Memberi izin akses lokasi otomatis tanpa popup browser. | Mengaktifkan **L121**. |
| **L123** | `)` | Menutup `browser.new_context(...)`. | Penutup **L117**. |
| **L124** | `page = context.new_page()` | Membuka 1 tab baru di dalam sesi browser. | Memakai **L117**; dipakai di **L139**, **L147**, **L149**, **L152**, **L159**. |
| **L125** | *(baris kosong)* | Pemisah sebelum callback network. | - |
| **L126** | `def on_response(response):` | Callback event network yang dipanggil otomatis oleh Playwright setiap ada HTTP response masuk. | Didaftarkan di **L139**; terpicu saat **L147** & **L159**. |
| **L127** | `if not current_category or response.status != 200:` | Saringan 1: abaikan bila belum di kategori aktif atau status HTTP bukan `200 OK`. | Membaca **L113 / L143**. |
| **L128** | `return` | Keluar dari callback tanpa memproses. | Guard **L127**. |
| **L129** | `if "blibli.com/backend/" not in response.url:` | Saringan 2: hanya proses respons dari API backend Blibli (mengabaikan tracker pihak ketiga seperti CrazyEgg/MoEngage, gambar, CSS, JS). | Filter setelah **L127**. |
| **L130** | `return` | Abaikan respons di luar `blibli.com/backend/`. | Guard **L129**. |
| **L131** | `try:` | Membungkus parsing JSON dengan `try/except` agar respons non-JSON tidak mematikan listener. | Pasangannya `except` di **L136-L137**. |
| **L132** | `items = parse_products(response.json(), current_category, seen_ids)` | Mengonversi respons backend menjadi JSON lalu mengekstrak daftar produk via `parse_products()`. | Memanggil **L45-L101**; mengirim **L113** & **L112**. |
| **L133** | `if items:` | Jika ada produk baru yang berhasil diekstrak. | Memeriksa hasil **L132**. |
| **L134** | `results.extend(items)` | Menggabungkan list produk baru ke penampung utama `results`. | Mengisi **L111** dengan hasil **L132**. |
| **L135** | `print(f"  [API HIT] +{len(items)} produk")` | Mencetak progres jumlah produk tertangkap ke terminal. | Membaca **L132**. |
| **L136** | `except Exception:` | Menangkap error jika body respons bukan JSON valid. | Menutup `try` **L131**. |
| **L137** | `pass` | Mengabaikan respons non-produk secara aman. | Bagian **L136**. |
| **L138** | *(baris kosong)* | Pemisah setelah definisi callback. | - |
| **L139** | `page.on("response", on_response)` | Memasang callback `on_response` ke event `"response"` pada tab `page`. | Menghubungkan **L124** (`page`) dengan **L126** (`on_response`). |
| **L140** | *(baris kosong)* | Pemisah sebelum loop kategori. | - |
| **L141** | `for cat_name, cat_url in targets.items():` | Mengulang setiap pasangan `(nama kategori, URL)` di `targets`. | Membaca **L110** (`targets`). |
| **L142** | `print(f"\n--- Blibli: {cat_name} ---")` | Mencetak header kategori yang sedang diuji. | Memakai **L141**. |
| **L143** | `current_category = cat_name` | Mengaktifkan nama kategori saat ini pada state listener. | Mengubah **L113**; dibaca di **L127** & **L132**. |
| **L144** | `seen_ids.clear()` | Mereset deduplikasi `seen_ids` per kategori baru. | Mereset **L112**. |
| **L145** | *(baris kosong)* | Pemisah sebelum blok navigasi. | - |
| **L146** | `try:` | Membungkus navigasi dan pengecekan blokir agar error jaringan tetap tertangani rapi. | Pasangannya `except` di **L161-L162**. |
| **L147** | `resp = page.goto(cat_url, wait_until="domcontentloaded", timeout=45000)` | Membuka halaman kategori Blibli (tunggu HTML dasar selesai dimuat, maks `45 s`). | Memakai **L124** & **L141**; hasil dipakai di **L148**. |
| **L148** | `status = resp.status if resp else 0` | Membaca kode status HTTP halaman (`200`, `403`, dll.). | Membaca **L147**; dipakai di **L149** & **L154**. |
| **L149** | `print(f"  [HTTP] {status} | {page.url[:100]}")` | Mencetak status HTTP dan URL akhir halaman. | Memakai **L148** & **L124**. |
| **L150** | `page.wait_for_timeout(4000)` | Menunggu `4000 ms` (`4 s`) agar teks halaman (termasuk pesan anti-bot atau XHR awal) selesai dirender. | Persiapan sebelum membaca `body` di **L152**. |
| **L151** | *(baris kosong)* | Pemisah menuju pengecekan blokir. | - |
| **L152** | `body = " ".join((page.inner_text("body") or "").split())` | Mengambil seluruh teks yang tampak di halaman lalu merapikan spasi/enter menjadi 1 baris teks. | Memakai **L124**; dicek di **L153**. |
| **L153** | `marker = next((m for m in BLOCK_MARKERS if m in body.lower()), None)` | Memeriksa apakah ada frasa blokir dari `BLOCK_MARKERS` (seperti `"ada aktivitas yang tidak biasa"`) pada teks halaman; mengembalikan frasa pertama yang cocok atau `None`. | Memakai **L17-L24** & **L152**; dicek di **L154**. |
| **L154** | `if status in (403, 429, 503) or marker:` | Kondisi **fail-fast** jika HTTP menolak akses atau halaman menampilkan teks anti-bot (meskipun status HTTP-nya `200 OK`, seperti perilaku Blibli). | Memeriksa **L148** & **L153**. |
| **L155** | `print(f"  [BLOCKED] HTTP {status}, marker={marker!r}")` | Mencetak bukti jelas status blokir & marker yang terdeteksi untuk dokumentasi. | Jalan bila **L154** True. |
| **L156** | `break` | Langsung menghentikan loop kategori tanpa melakukan scroll sia-sia atau mencoba bypass. | Keluar dari loop **L141** menuju **L164**. |
| **L157** | *(baris kosong)* | Pemisah sebelum loop scroll (hanya tercapai bila tidak terblokir). | - |
| **L158** | `for _ in range(scroll_times):` | Mengulang gerakan scroll sebanyak `scroll_times` (`5` kali). | Memakai **L106**. |
| **L159** | `page.mouse.wheel(0, 2200)` | Menggulir layar ke bawah `2200` piksel untuk memicu lazy-load produk berikutnya dari API backend. | Memakai **L124**; memicu **L126**. |
| **L160** | `time.sleep(2)` | Jeda `2` detik per scroll agar respons backend sempat diterima dan diparsing oleh `on_response()`. | Memakai **L2** (`time`). |
| **L161** | `except Exception as exc:` | Menangkap error navigasi/timeout tak terduga. | Menutup `try` **L146**. |
| **L162** | `print(f"  [ERROR] {cat_name}: {exc}")` | Mencetak pesan error kategori. | Memakai **L141** & **L161**. |
| **L163** | *(baris kosong)* | Pemisah sebelum menutup browser. | - |
| **L164** | `browser.close()` | Menutup Chromium dan membebaskan memori. | Menutup `browser` (**L116**). |
| **L165** | *(baris kosong)* | Pemisah antara crawling dan export. | - |
| **L166** | `if not results:` | Guard anti file kosong: saat Blibli memblokir (`0` produk), mencegah pembuatan file `.csv`/`.xlsx` kosong. | Memeriksa **L111** (`results`). |
| **L167** | `print("\n0 produk terkumpul; file output tidak dibuat.")` | Pesan ringkas bahwa tidak ada data tersimpan. | Jalan bila **L166** True. |
| **L168** | `return None` | Keluar dari fungsi dengan mengembalikan `None`. | Sesuai return type **L108**. |
| **L169** | *(baris kosong)* | Pemisah sebelum penulisan file. | - |
| **L170** | `OUTPUT_DIR.mkdir(parents=True, exist_ok=True)` | Membuat folder `crawler/data` otomatis bila belum ada. | Memakai **L9** (`OUTPUT_DIR`). |
| **L171** | `base = OUTPUT_DIR / f"blibli_api_{datetime.now().strftime('%Y%m%d_%H%M%S')}"` | Menyusun nama file dasar unik bertanggal agar run lama tidak tertimpa. | Memakai **L9** & **L3**; dipakai di **L173-L176**. |
| **L172** | `df = pd.DataFrame(results)` | Mengubah list produk menjadi tabel `pandas DataFrame` 9 kolom. | Memakai **L6** & **L111**; dipakai di **L173-L175**. |
| **L173** | `df.to_csv(f"{base}.csv", index=False, encoding="utf-8-sig")` | Mengekspor ke CSV tanpa nomor indeks baris pandas, dengan BOM `utf-8-sig` ramah Excel Windows. | Memakai **L171** & **L172**. |
| **L174** | `df.to_excel(f"{base}.xlsx", index=False)` | Mengekspor ke file Excel `.xlsx` menggunakan `openpyxl`. | Memakai **L171** & **L172**. |
| **L175** | `print(f"\nSelesai: {len(df)} produk -> {base}.csv & .xlsx")` | Mencetak total produk yang tersimpan beserta lokasi file outputnya. | Memakai **L171** & **L172**. |
| **L176** | `return base` | Mengembalikan path dasar file output ke pemanggil. | Memakai **L171**; sesuai **L108**. |
| **L177-L178** | *(2 baris kosong)* | Pemisah PEP 8 sebelum entrypoint. | - |
| **L179** | `if __name__ == "__main__":` | Guard standar Python agar `scrape_blibli()` hanya dieksekusi saat file dijalankan langsung, tidak saat di-`import` oleh unit test atau modul lain. | Mengontrol **L180**. |
| **L180** | `scrape_blibli()` | Memanggil fungsi utama dengan konfigurasi default. | Memanggil **L104-L176**. |
