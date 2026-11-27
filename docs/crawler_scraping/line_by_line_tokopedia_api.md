# Penjelasan Line-by-Line: `scrape_tokopedia_api.py`

Dokumen ini membedah **setiap baris (Baris 1 sampai Baris 197)** dari `crawler/src/scrape_tokopedia_api.py` menggunakan bahasa sehari-hari, penjelasan detail setiap istilah teknis, serta **hubungan antar baris** (variabel, fungsi, dan urutan eksekusi).

---

## Peta Relasi Antar-Baris (Urutan Eksekusi Nyata)

```text
L1-L31   : Import library & definisi konstanta (OUTPUT_DIR, BASE_URL, JAKARTA_GEO, SEARCH_TARGETS, BLOCK_MARKERS)
   |
   v
L196-197 : Entrypoint -> panggil scrape_tokopedia() [L111]
   |
   v
L111-131 : Siapkan penampung (results, seen_ids, current_category/keyword) & nyalakan Chromium + GPS Jakarta
   |
   v
L133-150 : Pasang listener on_response() ke page.on("response", ...) [L150]
   |
   v
L152-179 : Loop 9 target (kategori, keyword) -> buka URL /search?q=...&st=product [L159]
   |       -> cek blokir [L164-168] -> scroll 2x [L170-172] -> jeda 2 s & reset state [L176-179]
   |       (Setiap response GraphQL masuk selama L159 & L171 otomatis memicu L133!)
   +------> L133-148 : on_response() cek URL gql + cek post_data cocok current_keyword [L139-141]
   |                   -> panggil parse_products() [L143 -> L52]
   |                      |
   |                      +---> L52-L108 : parse_products() -> walk(payload) rekursif [L107 -> L56]
   |                                       -> _parse_price() [L34], _normalize_url() [L43]
   |                                       -> dedup global via seen_ids [L78-79] -> return ke L143 -> L145
   v
L181-193 : Tutup browser [L181] -> cek results kosong [L183] -> simpan CSV & XLSX [L187-193]
```

---

## Bedah Lengkap Setiap Baris (L1 - L197)

### Bagian 1: Import Library & Konstanta Global (L1 - L31)

| Baris | Kode | Penjelasan (Bahasa Manusia + Istilah Teknis) | Hubungan ke Baris Lain |
|---|---|---|---|
| **L1** | `import re` | Memuat modul bawaan Python **Regular Expression** (`re`) untuk mengekstrak pola karakter teks (di sini mengambil angka murni dari tulisan harga seperti `"Rp 27.500"`). | Dipakai di **L39** (`re.findall`). |
| **L2** | `import time` | Memuat modul `time` untuk memberi jeda tunggu (*sleep*) dalam satuan detik. | Dipakai di **L172** & **L177**. |
| **L3** | `from datetime import datetime` | Mengambil class `datetime` untuk mencatat jam crawling dan penamaan file output bertanggal. | Dipakai di **L54** & **L188**. |
| **L4** | `from pathlib import Path` | Mengambil class `Path` untuk membangun alamat folder/file secara aman lintas sistem operasi. | Dipakai di **L10** & **L115**. |
| **L5** | `from urllib.parse import quote_plus, unquote_plus` | Mengambil 2 fungsi encoder/decoder URL bawaan Python: `quote_plus` mengubah spasi menjadi `+` agar aman di alamat URL (misal `"kecap bango"` -> `"kecap+bango"`), sedangkan `unquote_plus` mengembalikannya ke teks biasa agar bisa dicocokkan. | `quote_plus` dipakai di **L153**; `unquote_plus` dipakai di **L139**. |
| **L6** | *(baris kosong)* | Pemisah standar PEP 8 antara import bawaan Python dan library pihak ketiga. | - |
| **L7** | `import pandas as pd` | Memuat library `pandas` (pengolah tabel DataFrame) untuk menyimpan data ke CSV dan Excel. | Dipakai di **L189-L191**. |
| **L8** | `from playwright.sync_api import sync_playwright` | Mengambil Playwright API versi **synchronous** untuk mengendalikan browser Chromium. | Dipakai di **L122**. |
| **L9** | *(baris kosong)* | Pemisah blok import dan konstanta. | - |
| **L10** | `OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data"` | Menentukan lokasi folder simpan hasil secara otomatis: naik 2 tingkat dari `crawler/src/scrape_tokopedia_api.py` lalu masuk ke `crawler/data`. | Dipakai di **L187** & **L188**. |
| **L11** | `BASE_URL = "https://www.tokopedia.com"` | Konstanta domain utama Tokopedia agar terpusat di satu tempat. | Dipakai di **L49** & **L153**. |
| **L12** | `JAKARTA_GEO = {"latitude": -6.175392, "longitude": 106.827153}` | Koordinat GPS Jakarta Pusat, diseragamkan dengan Klik Indomaret & Blibli supaya komparasi harga adil dari lokasi pembeli yang sama. | Dipakai di **L128**. |
| **L13** | *(baris kosong)* | Pemisah visual sebelum daftar target pencarian. | - |
| **L14** | `SEARCH_TARGETS = [` | Membuka **list of tuples** berisi daftar `(kategori, keyword)` yang akan dicari berurutan. | Dibaca sebagai default di **L116**. |
| **L15** | `("Food", "kecap bango"),` | Target 1: kategori `Food`, keyword `"kecap bango"` (dibuat spesifik `"kecap bango"` bukan `"bango"` saja agar tidak menarik produk non-pangan). | Di-unpack di loop **L152**. |
| **L16** | `("Food", "beras raja platinum"),` | Target 2: kategori `Food`, keyword `"beras raja platinum"`. | Di-unpack di **L152**. |
| **L17** | `("Food", "bimoli"),` | Target 3: kategori `Food`, keyword `"bimoli"`. | Di-unpack di **L152**. |
| **L18** | `("Body Care", "lifebuoy"),` | Target 4: kategori `Body Care`, keyword `"lifebuoy"`. | Di-unpack di **L152**. |
| **L19** | `("Body Care", "pepsodent"),` | Target 5: kategori `Body Care`, keyword `"pepsodent"`. | Di-unpack di **L152**. |
| **L20** | `("Body Care", "ponds"),` | Target 6: kategori `Body Care`, keyword `"ponds"`. | Di-unpack di **L152**. |
| **L21** | `("Home Care", "sunlight"),` | Target 7: kategori `Home Care`, keyword `"sunlight"`. | Di-unpack di **L152**. |
| **L22** | `("Home Care", "rinso"),` | Target 8: kategori `Home Care`, keyword `"rinso"`. | Di-unpack di **L152**. |
| **L23** | `("Home Care", "super pell"),` | Target 9: kategori `Home Care`, keyword `"super pell"`. | Di-unpack di **L152**. |
| **L24** | `]` | Menutup list `SEARCH_TARGETS`. | Penutup **L14**. |
| **L25** | *(baris kosong)* | Pemisah visual sebelum `BLOCK_MARKERS`. | - |
| **L26** | `BLOCK_MARKERS = (` | Membuka **tuple** (daftar teks konstan yang tidak bisa diubah) berisi frasa penanda halaman blokir keamanan/anti-bot. | Dicek di **L165**. |
| **L27** | `"verify you are human",` | Frasa umum halaman verifikasi anti-bot. | Dicek di **L165**. |
| **L28** | `"just a moment",` | Frasa umum halaman tunggu Cloudflare. | Dicek di **L165**. |
| **L29** | `"access denied",` | Frasa umum penolakan akses WAF/server. | Dicek di **L165**. |
| **L30** | `"captcha",` | Frasa penanda tantangan CAPTCHA. | Dicek di **L165**. |
| **L31** | `)` | Menutup tuple `BLOCK_MARKERS`. | Penutup **L26**. |
| **L32-L33** | *(2 baris kosong)* | Pemisah PEP 8 sebelum fungsi helper. | - |

---

### Bagian 2: Helper Normalisasi Harga & URL (L34 - L50)

| Baris | Kode | Penjelasan (Bahasa Manusia + Istilah Teknis) | Hubungan ke Baris Lain |
|---|---|---|---|
| **L34** | `def _parse_price(val) -> int | None:` | Fungsi helper internal untuk mengubah berbagai format harga (`int`, `float`, atau string `"Rp 27.500"`) menjadi bilangan bulat (`int`) Rupiah murni, atau `None` bila tidak valid. | Dipanggil di **L68**, **L69**, **L72**, dan **L73**. |
| **L35** | `if val is None or isinstance(val, bool):` | Menolak `None` dan `bool` (`True`/`False` di Python sebenarnya turunan `int`, jadi harus disaring agar `True` tidak dianggap harga `1`). | Guard awal untuk **L34**. |
| **L36** | `return None` | Kembalikan `None` jika input kosong atau boolean. | Keluar dari **L34**. |
| **L37** | `if isinstance(val, (int, float)):` | Jika nilai sudah berupa angka bulat (`int`) atau desimal (`float`) langsung dari API. | Mengecek `val` dari **L34**. |
| **L38** | `return int(round(val)) if val > 0 else None` | Bulatkan ke `int` selama nilainya lebih dari `0` (harga `<= 0` dianggap tidak valid dan dikembalikan `None`). | Keluar dari **L34**. |
| **L39** | `digits = "".join(re.findall(r"\d+", str(val)))` | Menggunakan regex `\d+` (temukan semua deretan digit angka) pada string seperti `"Rp 27.500"`, menghasilkan `["27", "500"]`, lalu digabung `"".join(...)` menjadi `"27500"`. | Memakai `re` (**L1**); hasilnya dicek di **L40**. |
| **L40** | `return int(digits) if digits else None` | Jika ada angka yang ditemukan, ubah menjadi `int` (`27500`); jika string tidak mengandung angka sama sekali, kembalikan `None`. | Keluar dari **L34**. |
| **L41-L42** | *(2 baris kosong)* | Pemisah PEP 8 antar fungsi. | - |
| **L43** | `def _normalize_url(raw_url: str | None) -> str:` | Fungsi helper internal untuk memastikan semua link produk memiliki awalan `https://...` yang lengkap dan bisa langsung diklik. | Dipanggil di **L98**. |
| **L44** | `if not raw_url:` | Jika URL kosong atau `None`. | Guard awal **L43**. |
| **L45** | `return ""` | Kembalikan string kosong `""`. | Keluar dari **L43**. |
| **L46** | `text = str(raw_url).strip()` | Ubah ke teks dan buang spasi di awal/akhir. | Dicek di **L47-L49**. |
| **L47** | `if text.startswith("http"):` | Jika sudah lengkap (`http://...` atau `https://...`), tidak perlu diubah. | Memeriksa **L46**. |
| **L48** | `return text` | Langsung kembalikan URL utuh. | Keluar dari **L43**. |
| **L49** | `return f"https:{text}" if text.startswith("//") else f"{BASE_URL}/{text.lstrip('/')}"` | Jika URL berbentuk *protocol-relative* (`//www.tokopedia.com/...`) tambahkan `https:`; jika berupa path relatif (`/unilever/bango`), gabungkan dengan `BASE_URL`. | Memakai **L11** (`BASE_URL`) dan **L46**. |
| **L50-L51** | *(2 baris kosong)* | Pemisah PEP 8 antar fungsi. | - |

---

### Bagian 3: Parser Rekursif GraphQL — `parse_products` (L52 - L109)

| Baris | Kode | Penjelasan (Bahasa Manusia + Istilah Teknis) | Hubungan ke Baris Lain |
|---|---|---|---|
| **L52** | `def parse_products(payload, category: str, seen_ids: set[str]) -> list[dict]:` | Fungsi pengubah payload JSON GraphQL Tokopedia menjadi list baris produk rapi dengan deduplikasi global. | Dipanggil oleh `on_response()` di **L143**. Menerima `seen_ids` dari **L118**. |
| **L53** | `rows: list[dict] = []` | Wadah sementara menampung produk baru yang ditemukan pada 1 respons GraphQL ini. | Diisi di **L89-L101**, dikembalikan di **L108**. |
| **L54** | `crawled_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")` | Stempel waktu lokal saat batch GraphQL ini diparsing. | Memakai **L3** (`datetime`); disimpan di **L99**. |
| **L55** | *(baris kosong)* | Pemisah sebelum fungsi dalam (*nested function*) `walk`. | - |
| **L56** | `def walk(node):` | Mendefinisikan fungsi **rekursif** (fungsi yang memanggil dirinya sendiri) untuk menelusuri struktur JSON GraphQL Tokopedia yang bersarang dalam (misal `[{data: {searchProductV5: {data: {products: [...]}}}}]`). | Dipanggil pertama kali di **L107**, lalu memanggil dirinya sendiri di **L59** dan **L105**. |
| **L57** | `if isinstance(node, list):` | Jika simpul saat ini adalah array (`list`), misalnya batch response GraphQL `[{...}]` atau daftar `products`. | Bagian rekursi **L56**. |
| **L58** | `for item in node:` | Ulangi setiap elemen di dalam list tersebut. | Memproses tiap elemen di **L59**. |
| **L59** | `walk(item)` | Panggil `walk()` ke setiap elemen list. | Rekursi kembali ke **L56**. |
| **L60** | `return` | Setelah seluruh elemen list ditelusuri, hentikan eksekusi cabang ini. | Keluar dari **L56**. |
| **L61** | `if not isinstance(node, dict):` | Jika simpul bukan `list` dan bukan `dict` (misal string, angka, boolean, `None`), tidak ada objek produk di dalamnya. | Basis berhenti (*base case*) rekursi **L56**. |
| **L62** | `return` | Berhenti menelusuri cabang ini. | Keluar dari **L56**. |
| **L63** | *(baris kosong)* | Pemisah menuju deteksi objek produk. | - |
| **L64** | `name = node.get("name")` | Ambil field `"name"` dari objek JSON saat ini. | Dicek di **L66**, dipakai di **L77** & **L92**. |
| **L65** | `price_obj = node.get("price")` | Ambil field `"price"` (di GraphQL V5 Tokopedia berbentuk dict `{"number": ..., "text": ..., "original": ...}`, di versi lain bisa berupa angka/string). | Dicek di **L66-L74**. |
| **L66** | `if isinstance(name, str) and len(name.strip()) >= 3 and "shop" in node and price_obj is not None:` | **Tanda pengenal pasti objek produk Tokopedia:** punya nama string minimal 3 karakter, punya kunci `"shop"` (informasi toko penjual — membedakan produk dari filter/kategori biasa), dan punya `price`. | Memeriksa **L64** & **L65**; mengontrol blok **L67-L102**. |
| **L67** | `if isinstance(price_obj, dict):` | Cek apakah `price` berbentuk objek dict (struktur `SearchProductV5Query`). | Cabang A ekstraksi harga (**L68-L70**). |
| **L68** | `price = _parse_price(price_obj.get("number") or price_obj.get("text"))` | Ambil harga aktif numerik dari `price.number`, atau fallback parsing teks `price.text`. | Memanggil **L34** (`_parse_price`); dipakai di **L76**, **L80**, **L84**, **L93**. |
| **L69** | `orig = _parse_price(price_obj.get("original"))` | Ambil harga coret/asli dari `price.original` (sering berupa string `"Rp 33.500"`). | Memanggil **L34**; dipakai di **L80**. |
| **L70** | `disc_raw = price_obj.get("discountPercentage") or node.get("discountPercentage")` | Ambil persentase diskon mentah dari dalam `price` atau langsung di `node`. | Dipakai di **L82-L83**. |
| **L71** | `else:` | Cabang B: jika `price_obj` bukan dict (melainkan angka/string langsung pada variasi GraphQL lama). | Cabang B ekstraksi harga (**L72-L74**). |
| **L72** | `price = _parse_price(node.get("priceInt") or price_obj)` | Ambil harga aktif dari `priceInt` atau langsung `price_obj`. | Memanggil **L34**. |
| **L73** | `orig = _parse_price(node.get("originalPrice") or price_obj)` | Ambil harga asli dari `originalPrice` atau fallback `price_obj`. | Memanggil **L34**. |
| **L74** | `disc_raw = node.get("discountPercentage")` | Ambil nilai diskon mentah dari `node`. | Dipakai di **L82-L83**. |
| **L75** | *(baris kosong)* | Pemisah menuju validasi harga & deduplikasi. | - |
| **L76** | `if price:` | Pastikan harga aktif berhasil diparsing dan bernilai `> 0` (bukan `None`). | Memeriksa hasil **L68/L72**. |
| **L77** | `key = str(node.get("id") or node.get("url") or name)` | Membentuk ID unik produk: utamakan `id` produk Tokopedia, fallback ke `url`, terakhir `name`. | Dicek di **L78** & ditambahkan ke set di **L79**. |
| **L78** | `if key not in seen_ids:` | Mengecek apakah produk ini belum pernah dicatat di seluruh run (`seen_ids` bersifat global lintas 9 keyword). | Memakai **L77** & **L118** (`seen_ids`). |
| **L79** | `seen_ids.add(key)` | Simpan `key` ke `seen_ids` agar tidak terduplikasi bila muncul lagi di scroll/keyword lain. | Mengubah `seen_ids` milik **L118**. |
| **L80** | `orig = orig if orig and orig >= price else price` | Menjaga integritas data: `original_price` selalu terisi dan tidak pernah lebih kecil dari harga aktif (`price`). | Memakai **L68/L72** & **L69/L73**; disimpan di **L94**. |
| **L81** | `discount = (` | Memulai normalisasi format label diskon menjadi string `"XX%"`. | Berlanjut ke **L82-L86**; disimpan di **L95**. |
| **L82** | `f"{disc_raw}%" if disc_raw not in (None, "", 0, "0") and not str(disc_raw).endswith("%")` | Jika API memberi angka diskon (misal `57`) tanpa tanda `%`, tambahkan `%` -> `"57%"`. | Memakai **L70/L74**. |
| **L83** | `else (str(disc_raw) if disc_raw not in (None, "", 0, "0") else (` | Jika API sudah mengirim dengan `%` (misal `"57%"`), langsung pakai; jika tidak ada, hitung manual di **L84**. | Fallback jika **L82** False. |
| **L84** | `f"{round(((orig - price) / orig) * 100)}%" if orig > price else "0%"` | Rumus cadangan menghitung persentase diskon dari selisih harga asli dan harga aktif, atau `"0%"` bila sama. | Memakai **L80** & **L68/L72**. |
| **L85** | `))` | Menutup blok ternary bersarang **L83-L84**. | Penutup **L83**. |
| **L86** | `)` | Menutup ekspresi `discount`. | Penutup **L81**. |
| **L87** | `shop = node.get("shop") if isinstance(node.get("shop"), dict) else {}` | Mengambil sub-objek `"shop"` secara aman (default `{}` bila bukan dict). | Dipakai di **L88**. |
| **L88** | `detail = " - ".join(p for p in (shop.get("name"), shop.get("city")) if p) or "N/A"` | Menggabungkan nama toko dan kota penjual dengan pemisah `" - "` (contoh: `"Unilever Official - Jakarta"`), melewati bagian yang kosong, atau `"N/A"` bila keduanya kosong. | Memakai **L87**; disimpan di **L96**. |
| **L89** | `rows.append(` | Menambahkan 1 baris produk ke list `rows`. | Mengisi **L53**. |
| **L90** | `{` | Membuka dictionary 9 kolom standar. | Penutup di **L100**. |
| **L91** | `"kategori": category,` | Kolom 1: kategori produk (`Food`, `Body Care`, `Home Care`). | Berasal dari **L52** (dikirim dari **L143 / L155**). |
| **L92** | `"nama_produk": name.strip(),` | Kolom 2: nama produk bersih dari spasi pinggir. | Berasal dari **L64**. |
| **L93** | `"price": price,` | Kolom 3: harga jual aktif (integer Rupiah). | Berasal dari **L68/L72**. |
| **L94** | `"original_price": orig,` | Kolom 4: harga asli/coret (integer Rupiah). | Berasal dari **L80**. |
| **L95** | `"discount": discount,` | Kolom 5: teks diskon (`"0%"` s/d `"99%"`). | Berasal dari **L81-L86**. |
| **L96** | `"detail_produk": detail.replace("\n", " ").strip(),` | Kolom 6: informasi toko & kota, dibersihkan dari newline agar aman di CSV. | Berasal dari **L88**. |
| **L97** | `"platform": "Tokopedia",` | Kolom 7: penanda platform sumber data. | Nilai konstan string. |
| **L98** | `"url": _normalize_url(node.get("url")),` | Kolom 8: URL produk penuh yang dinormalisasi. | Memanggil **L43-L49**. |
| **L99** | `"timestamp_crawling": crawled_at,` | Kolom 9: waktu crawling. | Berasal dari **L54**. |
| **L100** | `}` | Menutup dictionary 1 baris produk. | Penutup **L90**. |
| **L101** | `)` | Menutup `rows.append(...)`. | Penutup **L89**. |
| **L102** | `return` | Setelah objek produk ini selesai diproses, hentikan penelusuran ke child di dalamnya (supaya sub-objek seperti `shop` tidak ikut dipindai ulang sebagai produk). | Mencegah pemindaian tidak perlu di **L104-L105**. |
| **L103** | *(baris kosong)* | Pemisah menuju langkah rekursi untuk dict non-produk. | - |
| **L104** | `for value in node.values():` | Jika `node` adalah dict pembungkus (bukan produk, misal `{"data": {"searchProductV5": ...}}`), telusuri semua nilainya. | Bagian rekursi **L56**. |
| **L105** | `walk(value)` | Panggil `walk()` ke setiap nilai child untuk mencari produk lebih dalam. | Rekursi kembali ke **L56**. |
| **L106** | *(baris kosong)* | Pemisah setelah definisi fungsi dalam `walk`. | - |
| **L107** | `walk(payload)` | Memulai penelusuran rekursif dari akar `payload` JSON GraphQL. | Memanggil **L56-L105**. |
| **L108** | `return rows` | Mengembalikan seluruh baris produk baru yang ditemukan dari respons GraphQL ini. | Diterima oleh `items` di **L143**. |
| **L109-L110** | *(2 baris kosong)* | Pemisah PEP 8 antar fungsi. | - |

---

### Bagian 4: Fungsi Utama Crawler & Export — `scrape_tokopedia` (L111 - L197)

| Baris | Kode | Penjelasan (Bahasa Manusia + Istilah Teknis) | Hubungan ke Baris Lain |
|---|---|---|---|
| **L111** | `def scrape_tokopedia(` | Mendefinisikan fungsi orkestrator utama untuk Tokopedia. | Dipanggil oleh entrypoint di **L197**. |
| **L112** | `targets: list[tuple[str, str]] | None = None,` | Parameter opsional daftar `(kategori, keyword)` kustom; jika `None`, memakai default `SEARCH_TARGETS`. | Dipakai di **L116**. |
| **L113** | `scroll_times: int = 2,` | Jumlah scroll per keyword (default `2` kali — cukup memicu `60-120` produk per keyword tanpa membuat durasi run terlalu lama). | Dipakai di loop **L170**. |
| **L114** | `headless: bool = False,` | Menampilkan jendela browser secara nyata (`False`) atau tersembunyi (`True`). | Dipakai di **L123**. |
| **L115** | `) -> Path | None:` | Mengembalikan path dasar file output (`Path`) jika berhasil, atau `None` jika `0` produk. | Sesuai **L185** & **L193**. |
| **L116** | `search_list = targets or SEARCH_TARGETS` | Memilih daftar kustom jika dikirim, atau daftar 9 brand bawaan (`SEARCH_TARGETS`). | Memakai **L14-L24** & **L112**; di-loop di **L152**. |
| **L117** | `results: list[dict] = []` | Penampung utama seluruh baris produk dari 9 keyword. | Diisi di **L145**, dicek di **L183**, diubah ke DataFrame di **L189**. |
| **L118** | `seen_ids: set[str] = set()` | Set deduplikasi global lintas seluruh keyword dalam 1 run. | Dikirim ke `parse_products` di **L143**, dicek & diisi di **L78-L79**. |
| **L119** | `current_category = ""` | State kategori aktif saat ini agar `on_response()` tahu label kategori yang harus ditempel. | Dibaca di **L134** & **L143**; diubah di **L155** & direset di **L178**. |
| **L120** | `current_keyword = ""` | State keyword aktif saat ini untuk memvalidasi kecocokan request GraphQL (mencegah *cross-category bleed*). | Dibaca di **L140**; diubah di **L156** & direset di **L179**. |
| **L121** | *(baris kosong)* | Pemisah sebelum blok `with` Playwright. | - |
| **L122** | `with sync_playwright() as p:` | Menyalakan Playwright dengan context manager (`with`) agar proses driver browser otomatis dibersihkan saat selesai. | Memakai **L8**; `p` dipakai di **L123**. |
| **L123** | `browser = p.chromium.launch(headless=headless)` | Menjalankan browser Chromium. | Memakai **L122** & **L114**; dipakai di **L124**, ditutup di **L181**. |
| **L124** | `context = browser.new_context(` | Membuka profil sesi browser bersih (seperti jendela Incognito baru). | Memakai **L123**; dipakai di **L131**. |
| **L125** | `user_agent="Mozilla/5.0 ... Chrome/124.0.0.0 Safari/537.36",` | Menyetel identitas browser desktop Chrome 124 Windows. | Bagian **L124**. |
| **L126** | `viewport={"width": 1366, "height": 850},` | Menyetel ukuran layar desktop `1366 x 850` piksel. | Bagian **L124**. |
| **L127** | `locale="id-ID",` | Menyetel bahasa & format regional browser ke Indonesia (`id-ID`) agar mata uang dan teks tampil dalam Bahasa Indonesia. | Bagian **L124**. |
| **L128** | `geolocation=JAKARTA_GEO,` | Menyetel koordinat GPS ke Jakarta Pusat agar konsisten dengan Klik Indomaret. | Memakai **L12** (`JAKARTA_GEO`); diaktifkan oleh **L129**. |
| **L129** | `permissions=["geolocation"],` | Memberi izin akses lokasi otomatis tanpa popup browser. | Mengaktifkan **L128**. |
| **L130** | `)` | Menutup `browser.new_context(...)`. | Penutup **L124**. |
| **L131** | `page = context.new_page()` | Membuka 1 tab baru di browser. | Memakai **L124**; dipakai di **L150**, **L159**, **L161**, **L164**, **L171**. |
| **L132** | *(baris kosong)* | Pemisah sebelum fungsi callback network. | - |
| **L133** | `def on_response(response):` | Callback event network yang terpanggil otomatis tiap ada balasan HTTP masuk ke tab. | Didaftarkan di **L150**; terpicu saat **L159** & **L171**. |
| **L134** | `if not current_category or response.status != 200:` | Saringan 1: abaikan respons jika sedang tidak memproses kategori apa pun (misal saat transisi setelah **L178**) atau jika HTTP status bukan `200 OK`. | Membaca **L119 / L155 / L178**. |
| **L135** | `return` | Keluar dari callback tanpa memproses. | Guard **L134**. |
| **L136** | `# Tokopedia delivers search & catalog products via GraphQL XHR` | Komentar singkat menjelaskan alasan teknis kenapa filter **L137** membidik endpoint GraphQL. | Menjelaskan **L137**. |
| **L137** | `if "gql.tokopedia.com/graphql/" not in response.url:` | Saringan 2: hanya memproses respons dari server GraphQL Tokopedia (mengabaikan gambar, iklan pihak ketiga, CSS, JS). | Filter lanjutan setelah **L134**. |
| **L138** | `return` | Abaikan respons di luar GraphQL Tokopedia. | Guard **L137**. |
| **L139** | `post_data = unquote_plus(response.request.post_data or "").lower()` | Mengambil isi payload request `POST` GraphQL (`response.request.post_data`), men-decode `%20`/`+` menjadi spasi biasa via `unquote_plus`, dan mengubah ke huruf kecil agar pencocokan tidak sensitif huruf kapital. | Memakai **L5** (`unquote_plus`); dicek di **L140**. |
| **L140** | `if current_keyword and current_keyword.lower() not in post_data:` | **Saringan 3 (Anti-Race-Condition):** memastikan respons GraphQL yang masuk benar-benar milik `current_keyword` saat ini, bukan XHR telat dari keyword sebelumnya (mencegah produk *Bimoli* masuk kategori *Body Care*). | Memakai **L120 / L156 / L179** & **L139**. |
| **L141** | `return` | Tolak respons GraphQL yang tidak cocok dengan keyword aktif. | Guard **L140**. |
| **L142** | `try:` | Membungkus parsing JSON dengan `try/except` agar respons GraphQL non-produk (misal `Footer`/`Ticker`) tidak menyebabkan error. | Pasangannya `except` di **L147-L148**. |
| **L143** | `items = parse_products(response.json(), current_category, seen_ids)` | Mengonversi respons ke JSON lalu memanggil `parse_products()` untuk mengekstrak produk baru. | Memanggil **L52-L108**; mengirim **L119** & **L118**. |
| **L144** | `if items:` | Jika ada produk baru yang berhasil diekstrak. | Memeriksa hasil **L143**. |
| **L145** | `results.extend(items)` | Menambahkan seluruh baris produk baru ke penampung utama `results`. | Mengisi **L117** dengan hasil **L143**. |
| **L146** | `print(f"  [API HIT] +{len(items)} produk")` | Mencetak jumlah produk yang baru tertangkap ke terminal. | Membaca **L143**. |
| **L147** | `except Exception:` | Menangkap error parsing dari respons non-JSON/non-produk. | Menutup `try` **L142**. |
| **L148** | `pass` | Mengabaikan respons non-produk dengan aman. | Bagian **L147**. |
| **L149** | *(baris kosong)* | Pemisah setelah definisi callback. | - |
| **L150** | `page.on("response", on_response)` | Mendaftarkan `on_response` ke tab `page` sehingga aktif memantau seluruh lalu lintas respons. | Menghubungkan **L131** (`page`) dan **L133** (`on_response`). |
| **L151** | *(baris kosong)* | Pemisah sebelum loop utama 9 keyword. | - |
| **L152** | `for idx, (cat_name, keyword) in enumerate(search_list):` | Mengulang setiap pasangan `(cat_name, keyword)` disertai nomor urut `idx` (`0` s/d `8`) menggunakan `enumerate()` (berguna di **L176** agar tidak ada jeda sia-sia setelah keyword terakhir). | Membaca **L116** (`search_list`); `idx` dipakai di **L176**. |
| **L153** | `search_url = f"{BASE_URL}/search?q={quote_plus(keyword)}&st=product"` | Menyusun URL pencarian khusus produk (`st=product`) dengan encoding URL aman (`quote_plus` mengubah `"kecap bango"` -> `"kecap+bango"`). | Memakai **L11**, **L5**, **L152**; dipakai di **L159**. |
| **L154** | `print(f"\n--- Tokopedia [{cat_name}]: {keyword} ---")` | Mencetak penanda kategori dan keyword yang sedang berjalan. | Memakai **L152**. |
| **L155** | `current_category = cat_name` | Mengaktifkan kategori target di state listener. | Mengubah **L119**; dibaca di **L134** & **L143**. |
| **L156** | `current_keyword = keyword` | Mengaktifkan keyword target di state listener. | Mengubah **L120**; dibaca di **L140**. |
| **L157** | *(baris kosong)* | Pemisah sebelum navigasi halaman. | - |
| **L158** | `try:` | Membungkus navigasi & scroll tiap keyword agar 1 error/timeout tidak menghentikan penyimpanan hasil keyword sebelumnya. | Pasangannya `except` di **L173-L174**. |
| **L159** | `resp = page.goto(search_url, wait_until="domcontentloaded", timeout=45000)` | Membuka halaman pencarian Tokopedia (tunggu struktur HTML selesai dimuat, maks `45 s`). Memicu request awal `SearchProductV5Query` yang ditangkap **L133**. | Memakai **L131** & **L153**; memicu **L133**; hasil dipakai di **L160**. |
| **L160** | `status = resp.status if resp else 0` | Mengambil kode status HTTP halaman (`200`, `403`, dll.). | Membaca **L159**; dipakai di **L161** & **L166**. |
| **L161** | `print(f"  [HTTP] {status} | {page.url[:100]}")` | Mencetak status HTTP dan 100 karakter pertama URL akhir. | Memakai **L160** & **L131**. |
| **L162** | `page.wait_for_timeout(4000)` | Menunggu `4000 ms` (`4 s`) lewat timer Playwright agar panggilan GraphQL awal selesai dan teks halaman ter-render. | Memberi waktu bagi **L133** & sebelum membaca DOM di **L164**. |
| **L163** | *(baris kosong)* | Pemisah menuju pengecekan blokir. | - |
| **L164** | `body = " ".join((page.inner_text("body") or "").split())` | Mengambil seluruh teks terlihat pada halaman (`body`), merapikan spasi/enter menjadi satu baris teks. | Memakai **L131**; dicek di **L165**. |
| **L165** | `marker = next((m for m in BLOCK_MARKERS if m in body.lower()), None)` | Memeriksa apakah ada satu pun frasa dari `BLOCK_MARKERS` di dalam teks halaman; `next(..., None)` mengembalikan frasa pertama yang cocok atau `None` jika aman. | Memakai **L26-L31** & **L164**; dicek di **L166**. |
| **L166** | `if status in (403, 429, 503) or marker:` | Kondisi deteksi blokir: status HTTP `403` (Forbidden), `429` (Too Many Requests), `503` (Service Unavailable), atau teks challenge terdeteksi. | Memeriksa **L160** & **L165**. |
| **L167** | `print(f"  [BLOCKED] HTTP {status}, marker={marker!r}")` | Mencetak bukti status & marker blokir dengan jelas. | Jalan bila **L166** True. |
| **L168** | `break` | Hentikan loop `search_list` segera (**fail-fast**) tanpa mencoba bypass; data yang sudah terkumpul dari keyword sebelumnya tetap aman untuk disimpan di **L187-L192**. | Keluar dari loop **L152** menuju **L181**. |
| **L169** | *(baris kosong)* | Pemisah sebelum loop scroll. | - |
| **L170** | `for _ in range(scroll_times):` | Mengulang gerakan scroll sebanyak `scroll_times` (default `2` kali). | Memakai **L113**. |
| **L171** | `page.mouse.wheel(0, 2200)` | Menggulir layar ke bawah `2200` piksel untuk memicu Tokopedia memuat halaman produk berikutnya lewat GraphQL. | Memakai **L131**; memicu XHR baru yang ditangkap **L133**. |
| **L172** | `time.sleep(2)` | Jeda `2` detik per scroll agar respons GraphQL sempat tiba dan diproses oleh `on_response()`. | Memakai **L2** (`time`); memberi waktu bagi **L133**. |
| **L173** | `except Exception as exc:` | Menangkap error jaringan/timeout pada keyword saat ini agar tidak mematikan seluruh run. | Menutup `try` **L158**. |
| **L174** | `print(f"  [ERROR] {keyword}: {exc}")` | Menampilkan pesan error beserta nama keyword-nya. | Memakai **L152** & **L173**. |
| **L175** | *(baris kosong)* | Pemisah menuju fase tenang (*cooldown*) & reset state. | - |
| **L176** | `if idx < len(search_list) - 1:` | Cek apakah masih ada keyword berikutnya (bukan iterasi terakhir). | Memakai `idx` (**L152**) & **L116**. |
| **L177** | `time.sleep(2)` | Jeda sopan `2` detik sebelum berpindah ke keyword berikutnya sekaligus memberi waktu XHR terakhir dari keyword saat ini selesai masuk ke kategori yang benar. | Memakai **L2** (`time`). |
| **L178** | `current_category = ""` | Mematikan state kategori setelah keyword selesai agar tidak ada XHR liar yang ikut masuk saat transisi. | Mereset **L119**; mengaktifkan guard **L134**. |
| **L179** | `current_keyword = ""` | Mematikan state keyword setelah selesai. | Mereset **L120**. |
| **L180** | *(baris kosong)* | Pemisah sebelum menutup browser. | - |
| **L181** | `browser.close()` | Menutup browser Chromium dan membebaskan RAM. | Menutup `browser` (**L123**). |
| **L182** | *(baris kosong)* | Pemisah antara crawling dan export file. | - |
| **L183** | `if not results:` | Guard anti file kosong: jika total produk `0`, tidak perlu membuat file CSV/Excel kosong. | Memeriksa **L117** (`results`). |
| **L184** | `print("\n0 produk terkumpul; file output tidak dibuat.")` | Pesan status saat tidak ada data. | Jalan bila **L183** True. |
| **L185** | `return None` | Mengakhiri fungsi lebih awal. | Sesuai return type **L115**. |
| **L186** | *(baris kosong)* | Pemisah sebelum penulisan output. | - |
| **L187** | `OUTPUT_DIR.mkdir(parents=True, exist_ok=True)` | Memastikan folder `crawler/data` sudah ada sebelum menulis file. | Memakai **L10** (`OUTPUT_DIR`). |
| **L188** | `base = OUTPUT_DIR / f"tokopedia_api_{datetime.now().strftime('%Y%m%d_%H%M%S')}"` | Menyusun path dasar file unik dengan stempel waktu agar hasil run lama tidak tertimpa. | Memakai **L10** & **L3**; dipakai di **L190-L193**. |
| **L189** | `df = pd.DataFrame(results)` | Mengonversi seluruh list produk menjadi tabel `pandas DataFrame` (9 kolom sesuai **L91-L99**). | Memakai **L7** & **L117**; dipakai di **L190-L192**. |
| **L190** | `df.to_csv(f"{base}.csv", index=False, encoding="utf-8-sig")` | Menulis tabel ke CSV tanpa indeks baris bawaan pandas, dengan BOM `utf-8-sig` agar simbol/emoji nama produk terbaca rapi di Microsoft Excel Windows. | Memakai **L188** & **L189**. |
| **L191** | `df.to_excel(f"{base}.xlsx", index=False)` | Menulis tabel ke file workbook Excel `.xlsx` (menggunakan engine `openpyxl`). | Memakai **L188** & **L189**. |
| **L192** | `print(f"\nSelesai: {len(df)} produk -> {base}.csv & .xlsx")` | Mencetak ringkasan total baris tersimpan dan path outputnya. | Memakai **L188** & **L189**. |
| **L193** | `return base` | Mengembalikan path dasar file output ke pemanggil. | Memakai **L188**; sesuai **L115**. |
| **L194-L195** | *(2 baris kosong)* | Pemisah PEP 8 sebelum entrypoint. | - |
| **L196** | `if __name__ == "__main__":` | Guard standar Python agar `scrape_tokopedia()` hanya berjalan saat file dieksekusi langsung, bukan saat di-`import` oleh modul lain/test. | Mengontrol **L197**. |
| **L197** | `scrape_tokopedia()` | Menjalankan fungsi utama dengan 9 keyword default (`SEARCH_TARGETS`), `scroll_times=2`, `headless=False`. | Memanggil **L111-L193**. |
