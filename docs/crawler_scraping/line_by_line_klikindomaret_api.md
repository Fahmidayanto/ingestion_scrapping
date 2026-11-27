# Penjelasan Line-by-Line: `scrape_klikindomaret_api.py`

Dokumen ini membedah **setiap baris (Baris 1 sampai Baris 162)** dari `crawler/src/scrape_klikindomaret_api.py` dengan bahasa sehari-hari, penjelasan detail istilah teknis, serta **hubungan langsung antar baris** (variabel, fungsi, dan alur eksekusi).

---

## Peta Relasi Antar-Baris (Urutan Eksekusi Nyata)

Meskipun Python membaca file dari atas ke bawah (mendefinisikan konstanta dan fungsi dulu), urutan eksekusi sebenarnya saat script dijalankan adalah:

```text
L1-L21   : Import library & siapkan konstanta (OUTPUT_DIR, BASE_URL, CATEGORIES)
   |
   v
L161-162 : Python masuk ke entrypoint -> panggil scrape_klikindomaret_api() [L86]
   |
   v
L86-L105 : Siapkan penampung (results, seen_ids) & nyalakan browser Chromium + GPS Jakarta
   |
   v
L107-120 : Pasang listener on_response() ke page.on("response", ...) [L120]
   |
   v
L122-144 : Loop kategori -> buka URL [L128] -> cek 403 [L131] -> scroll 5x [L140-142]
   |         (Setiap response API masuk selama L128 & L141 otomatis memicu L107!)
   +------> L107-118 : on_response() filter URL -> panggil parse_products() [L113 -> L35]
   |                     |
   |                     +---> L35-L83 : parse_products() -> panggil _iter_product_nodes() [L39 -> L24]
   |                                     -> dedup via seen_ids [L48-50] -> return rows ke L113 -> L115
   v
L146-158 : Tutup browser [L146] -> cek results kosong [L148] -> simpan CSV & XLSX [L152-158]
```

---

## Bedah Lengkap Setiap Baris (L1 - L162)

### Bagian 1: Import Library & Konstanta Global (L1 - L21)

| Baris | Kode | Penjelasan (Bahasa Manusia + Istilah Teknis) | Hubungan ke Baris Lain |
|---|---|---|---|
| **L1** | `import time` | Memuat modul bawaan Python `time` untuk memberi jeda tunggu (*sleep*) dalam hitungan detik agar halaman sempat selesai memuat data. | Dipakai di **L135** (`time.sleep(4)`) dan **L142** (`time.sleep(2)`). |
| **L2** | `from datetime import datetime` | Mengambil class `datetime` dari modul bawaan Python untuk membaca tanggal dan jam komputer saat ini (*timestamp*). | Dipakai di **L37** (timestamp kolom `timestamp_crawling`) dan **L153** (penamaan file output). |
| **L3** | `from pathlib import Path` | Mengambil class `Path` (cara modern & aman lintas OS Windows/Linux untuk mengelola alamat folder dan file). | Dipakai di **L8** (`Path(__file__)`) dan **L90** (type hint return `Path | None`). |
| **L4** | *(baris kosong)* | Pemisah standar PEP 8 antara import bawaan Python (*stdlib*) dan library pihak ketiga (*third-party*). | Memisahkan **L1-L3** dengan **L5-L6**. |
| **L5** | `import pandas as pd` | Memuat library `pandas` (alat pengolah data tabel di Python) dengan nama pendek `pd` untuk membuat tabel (*DataFrame*) dan mengekspornya ke CSV & Excel. | Dipakai di **L154-L156**. |
| **L6** | `from playwright.sync_api import sync_playwright` | Mengambil `sync_playwright` dari library Playwright versi **synchronous** (dijalankan berurutan baris demi baris, bukan `async/await`) untuk mengendalikan browser Chromium. | Dipakai di **L97**. |
| **L7** | *(baris kosong)* | Pemisah antara blok import dan blok konstanta global. | - |
| **L8** | `OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data"` | Menentukan lokasi folder simpan data secara dinamis: `__file__` adalah file script ini (`.../crawler/src/scrape_klikindomaret_api.py`), `.resolve()` mengubahnya jadi alamat absolut, `.parent` pertama naik ke folder `src`, `.parent` kedua naik ke `crawler`, lalu `/ "data"` menunjuk ke `crawler/data`. | Dipakai di **L152** (buat folder jika belum ada) dan **L153** (path dasar file CSV/XLSX). |
| **L9** | `BASE_URL = "https://www.klikindomaret.com"` | Menyimpan alamat domain utama dalam 1 konstanta agar tidak perlu mengetik ulang alamat domain di banyak tempat (mengurangi risiko typo). | Dipakai di **L12-L20** (membangun URL kategori) dan **L68** (membangun URL produk). |
| **L10** | *(baris kosong)* | Pemisah visual sebelum deklarasi dictionary `CATEGORIES`. | - |
| **L11** | `CATEGORIES = {` | Membuka struktur data **dictionary** (pasangan `kunci: nilai`) untuk memetakan nama kategori yang mudah dibaca manusia ke alamat URL-nya. | Dibaca di **L92** sebagai sumber target default. |
| **L12** | `"Makanan": f"{BASE_URL}/xpress/category/makanan",` | Pasangan kunci `"Makanan"` dengan **f-string** (teks yang menyisipkan nilai variabel `{BASE_URL}` otomatis) menjadi URL kategori Makanan. | Memakai **L9** (`BASE_URL`); dipilih secara default di **L92**. |
| **L13** | `"Dapur & Bahan Masakan": f"{BASE_URL}/xpress/category/dapur-bahan-masakan",` | URL kategori Dapur & Bahan Masakan. | Memakai **L9** (`BASE_URL`); bisa dipilih saat memanggil **L86**. |
| **L14** | `"Minuman": f"{BASE_URL}/xpress/category/minuman",` | URL kategori Minuman. | Memakai **L9**; opsional untuk argumen `categories` di **L87**. |
| **L15** | `"Ibu & Anak": f"{BASE_URL}/xpress/category/ibu-anak",` | URL kategori Ibu & Anak. | Memakai **L9**; opsional untuk **L87**. |
| **L16** | `"Kesehatan & Kebersihan": f"{BASE_URL}/xpress/category/kesehatan-kebersihan",` | URL kategori Kesehatan & Kebersihan. | Memakai **L9**; opsional untuk **L87**. |
| **L17** | `"Kebutuhan Rumah": f"{BASE_URL}/xpress/category/kebutuhan-rumah",` | URL kategori Kebutuhan Rumah. | Memakai **L9**; opsional untuk **L87**. |
| **L18** | `"Perawatan Diri": f"{BASE_URL}/xpress/category/perawatan-diri",` | URL kategori Perawatan Diri. | Memakai **L9**; opsional untuk **L87**. |
| **L19** | `"Makanan Hewan": f"{BASE_URL}/xpress/category/makanan-hewan",` | URL kategori Makanan Hewan. | Memakai **L9**; opsional untuk **L87**. |
| **L20** | `"Lainnya": f"{BASE_URL}/xpress/category/lainnya",` | URL kategori Lainnya. | Memakai **L9**; opsional untuk **L87**. |
| **L21** | `}` | Menutup dictionary `CATEGORIES`. | Penutup blok **L11**. |
| **L22-L23** | *(2 baris kosong)* | Standar PEP 8: 2 baris kosong sebelum definisi fungsi tingkat atas (*top-level function*). | - |

---

### Bagian 2: Helper Ekstraksi Array JSON — `_iter_product_nodes` (L24 - L32)

| Baris | Kode | Penjelasan (Bahasa Manusia + Istilah Teknis) | Hubungan ke Baris Lain |
|---|---|---|---|
| **L24** | `def _iter_product_nodes(payload):` | Mendefinisikan fungsi internal (diawali `_` sebagai konvensi bahwa fungsi ini hanya pembantu internal file ini). `payload` adalah data JSON mentah hasil konversi dari respons server. | Dipanggil oleh `parse_products()` di **L39**. |
| **L25** | `data = payload.get("data") if isinstance(payload, dict) else None` | Mengecek apakah `payload` berbentuk objek JSON (`dict`). Jika ya, ambil isi kunci `"data"` dengan `.get()` (aman, tidak error bila kunci tidak ada); jika bukan `dict`, isi `None`. | Membaca parameter `payload` dari **L24**; hasilnya dicek di **L26** & **L28**. |
| **L26** | `if isinstance(data, list):` | Mengecek apakah isi `data` langsung berupa daftar/array (`list`) produk. | Memeriksa `data` dari **L25**. |
| **L27** | `return data` | Jika `data` sudah berupa `list`, langsung kembalikan list tersebut ke pemanggil. | Mengembalikan hasil ke loop **L39**. |
| **L28** | `if isinstance(data, dict):` | Jika `data` masih berupa pembungkus objek (`dict`, misalnya `{"content": [...], "totalPages": 5}`), masuk ke pengecekan kunci di dalamnya. | Memeriksa `data` dari **L25**. |
| **L29** | `for key in ("content", "products", "items"):` | Mencoba 3 nama kunci paling umum yang dipakai API katalog Klik Indomaret (`content`, `products`, `items`) secara berurutan. | Berjalan jika **L28** bernilai True. |
| **L30** | `if isinstance(data.get(key), list):` | Mengecek apakah nilai di balik kunci tersebut benar-benar berupa `list` (bukan angka atau `None`). | Memakai `key` dari **L29** dan `data` dari **L25**. |
| **L31** | `return data[key]` | Begitu ketemu list produk, langsung kembalikan daftar produk tersebut dan hentikan fungsi. | Mengembalikan hasil ke loop **L39**. |
| **L32** | `return []` | Jika struktur JSON ternyata bukan daftar produk (misalnya JSON konfigurasi atau metadata lain), kembalikan list kosong `[]` agar loop di pemanggil tidak crash. | Mengembalikan list kosong ke **L39**. |
| **L33-L34** | *(2 baris kosong)* | Pemisah PEP 8 antar fungsi. | - |

---

### Bagian 3: Parsing, Normalisasi & Deduplikasi Produk — `parse_products` (L35 - L83)

| Baris | Kode | Penjelasan (Bahasa Manusia + Istilah Teknis) | Hubungan ke Baris Lain |
|---|---|---|---|
| **L35** | `def parse_products(payload, category_name: str, seen_ids: set[str]) -> list[dict]:` | Mendefinisikan fungsi pengubah JSON mentah menjadi list baris produk rapi. **Type hints** (`: str`, `: set[str]`, `-> list[dict]`) memberi petunjuk tipe data input & output agar mudah dibaca dan dicek tool. | Dipanggil oleh `on_response()` di **L113**. Menerima `seen_ids` dari **L94**. |
| **L36** | `rows = []` | Menyiapkan list sementara untuk menampung produk valid yang baru ditemukan dari satu respons API ini. | Diisi di **L70-L82**, dikembalikan di **L83**. |
| **L37** | `crawled_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")` | Mengambil jam saat ini lalu memformatnya (`strftime` = *string format time*) menjadi teks standar `YYYY-MM-DD HH:MM:SS` sekali saja untuk seluruh batch ini. | Memakai `datetime` (**L2**); ditulis ke field `timestamp_crawling` di **L80**. |
| **L38** | *(baris kosong)* | Pemisah visual antara inisialisasi variabel dan loop utama. | - |
| **L39** | `for node in _iter_product_nodes(payload):` | Memanggil `_iter_product_nodes(payload)` lalu mengulang (*loop*) satu per satu setiap objek produk (`node`). | Memanggil **L24-L32**; `node` diproses di **L40-L82**. |
| **L40** | `if not isinstance(node, dict):` | Penjagaan defensif: memastikan `node` adalah objek JSON (`dict`), bukan angka/teks liar. | Memeriksa `node` dari **L39**. |
| **L41** | `continue` | Jika bukan `dict`, lewati item ini dan langsung lanjut ke item berikutnya di loop **L39**. | Melompat kembali ke **L39**. |
| **L42** | `name = node.get("productName") or node.get("name")` | Mengambil nama produk dari kunci utama `"productName"`; jika kosong/`None`, pakai cadangan (**fallback**) `"name"`. | Dicek di **L44**, dipakai untuk key cadangan **L47**, dan disimpan di **L73**. |
| **L43** | `raw_price = node.get("price")` | Mengambil harga dasar dari JSON. | Dicek di **L44**, dipakai menghitung harga di **L52-L53**. |
| **L44** | `if not name or raw_price is None:` | Validasi minimal: jika nama kosong atau harga tidak ada (`is None` dipakai agar harga `0` tetap terbedakan dari data kosong), berarti objek ini bukan produk valid. | Memeriksa **L42** dan **L43**. |
| **L45** | `continue` | Lewati objek tidak valid tersebut. | Melompat kembali ke **L39**. |
| **L46** | *(baris kosong)* | Pemisah visual menuju blok deduplikasi. | - |
| **L47** | `key = str(node.get("productId") or node.get("plu") or name)` | Membuat pengenal unik produk: utamakan `productId`, kalau tidak ada pakai `plu` (kode SKU internal Indomaret), terakhir fallback ke `name`, lalu ubah jadi `str` agar konsisten. | Memakai `name` (**L42**); dicek di **L48** dan disimpan ke set di **L50**. |
| **L48** | `if key in seen_ids:` | Mengecek apakah `key` produk ini sudah ada di `seen_ids`. Pencarian di `set` sangat cepat (rata-rata `O(1)`). | Memakai `key` (**L47**) dan `seen_ids` (dari **L94 -> L113 -> L35**). |
| **L49** | `continue` | Jika sudah pernah diambil sebelumnya dalam kategori ini, lewati agar tidak terjadi duplikasi data. | Melompat kembali ke **L39**. |
| **L50** | `seen_ids.add(key)` | Mendaftarkan `key` produk baru ini ke `seen_ids` (*in-place mutation* pada `set` yang sama milik **L94**, sehingga respons API berikutnya langsung tahu produk ini sudah diambil). | Mengubah isi `seen_ids` yang dideklarasikan di **L94**. |
| **L51** | *(baris kosong)* | Pemisah visual menuju blok kalkulasi harga & diskon. | - |
| **L52** | `price = node.get("finalPrice") or raw_price` | Menentukan harga jual aktif: jika ada `finalPrice` (harga setelah promo) gunakan itu; jika `None`/kosong, gunakan `raw_price`. | Memakai `raw_price` (**L43**); dipakai di **L53**, **L55-L56**, dan **L74**. |
| **L53** | `orig_price = raw_price if raw_price >= price else price` | Menentukan harga coret/asli (*original price*): pakai `raw_price` selama lebih besar atau sama dengan `price`, untuk mencegah anomali harga coret lebih kecil dari harga jual. | Memakai **L43** dan **L52**; dipakai di **L55-L56** dan **L75**. |
| **L54** | `discount = node.get("discountText") or (` | Mengambil teks diskon langsung dari API (`discountText`, misal `"20%"`). Jika tidak tersedia, lanjut hitung manual di **L55-L57**. | Berlanjut ke **L55-L58**; disimpan di **L76**. |
| **L55** | `f"{round(((orig_price - price) / orig_price) * 100)}%"` | Rumus persentase diskon: selisih harga asli dikurangi harga aktif, dibagi harga asli, dikali 100, lalu dibulatkan (`round`) dan ditambah tanda `%`. | Memakai **L52** dan **L53**; hanya dieksekusi jika syarat **L56** True. |
| **L56** | `if orig_price > price` | Syarat agar rumus **L55** hanya dihitung saat benar-benar ada potongan harga (sekaligus mencegah error pembagian dengan nol jika `orig_price == 0`). | Mengontrol **L55** dan **L57**. |
| **L57** | `else "0%"` | Jika tidak ada diskon (`orig_price == price`), isi standar `"0%"`. | Nilai fallback jika **L56** False. |
| **L58** | `)` | Menutup ekspresi multiline penentuan `discount`. | Penutup **L54**. |
| **L59** | *(baris kosong)* | Pemisah visual menuju blok deskripsi & URL. | - |
| **L60** | `desc_list = node.get("descriptionList")` | Mengambil daftar rincian produk dari API (biasanya berupa list berisi objek `{"title": "Deskripsi Produk", "content": "..."}`). | Dicek di **L61-L65**. |
| **L61** | `first_desc = (` | Awal ekspresi untuk mengambil isi deskripsi pertama secara aman. | Berlanjut ke **L62-L65**; dipakai di **L66**. |
| **L62** | `desc_list[0].get("content")` | Mengambil teks `"content"` dari elemen indeks pertama (`[0]`) di `desc_list`. | Hanya dijalankan bila syarat **L63** terpenuhi. |
| **L63** | `if isinstance(desc_list, list) and desc_list and isinstance(desc_list[0], dict)` | Validasi 3 lapis: pastikan `desc_list` adalah list, tidak kosong, dan elemen pertamanya adalah `dict` agar tidak memicu `IndexError` atau `AttributeError`. | Mengamankan **L62**. |
| **L64** | `else None` | Jika `descriptionList` kosong atau formatnya berbeda, kembalikan `None`. | Fallback jika **L63** False. |
| **L65** | `)` | Menutup ekspresi `first_desc`. | Penutup **L61**. |
| **L66** | `detail = first_desc or node.get("description") or node.get("brandName") or node.get("uom") or "N/A"` | Rantai fallback untuk kolom `detail_produk`: utamakan `first_desc`, lalu `description`, lalu `brandName`, lalu `uom` (*unit of measure*, misal `PCK`), dan terakhir `"N/A"` bila semua kosong. | Memakai **L61**; dibersihkan & disimpan di **L77**. |
| **L67** | `slug = node.get("permalink") or node.get("url") or ""` | Mengambil potongan alamat produk (`permalink`, contoh: `"bango-kecap-manis-210ml"`), fallback ke `"url"`, atau string kosong `""`. | Dipakai membangun `full_url` di **L68**. |
| **L68** | `full_url = slug if str(slug).startswith("http") else (f"{BASE_URL}/xpress/{str(slug).lstrip('/')}" if slug else "")` | Jika `slug` sudah berupa URL penuh (`http...`), langsung pakai; jika masih potongan path, buang garis miring di depan (`.lstrip('/')`) lalu gabung dengan `BASE_URL/xpress/`; jika kosong, jadikan `""`. | Memakai **L9** (`BASE_URL`) dan **L67** (`slug`); disimpan di **L79**. |
| **L69** | *(baris kosong)* | Pemisah visual sebelum menyusun dictionary output. | - |
| **L70** | `rows.append(` | Menambahkan 1 baris produk yang sudah bersih ke dalam list `rows`. | Mengisi `rows` (**L36**). |
| **L71** | `{` | Membuka dictionary 9 kolom standar untuk 1 baris produk. | Pasangan penutup di **L81**. |
| **L72** | `"kategori": category_name,` | Kolom 1: nama kategori (misal `"Makanan"`). | Berasal dari parameter **L35** (dikirim dari `current_category` di **L113** / **L124**). |
| **L73** | `"nama_produk": str(name).strip(),` | Kolom 2: nama produk yang sudah dibuang spasi berlebih di awal/akhirnya (`.strip()`). | Berasal dari **L42**. |
| **L74** | `"price": price,` | Kolom 3: harga aktif produk. | Berasal dari **L52**. |
| **L75** | `"original_price": orig_price,` | Kolom 4: harga asli/coret produk. | Berasal dari **L53**. |
| **L76** | `"discount": discount,` | Kolom 5: persentase/label diskon. | Berasal dari **L54-L58**. |
| **L77** | `"detail_produk": str(detail).replace("\n", " ").strip(),` | Kolom 6: detail produk dengan karakter baris baru (`\n`) diganti spasi agar tidak memecah baris saat dibuka sebagai file CSV. | Berasal dari **L66**. |
| **L78** | `"platform": "Klik Indomaret",` | Kolom 7: label sumber platform (berguna saat nanti digabung dengan Tokopedia/Blibli). | Nilai konstan string. |
| **L79** | `"url": full_url,` | Kolom 8: link penuh halaman produk. | Berasal dari **L68**. |
| **L80** | `"timestamp_crawling": crawled_at,` | Kolom 9: waktu pengambilan data. | Berasal dari **L37**. |
| **L81** | `}` | Menutup dictionary 1 baris produk. | Penutup **L71**. |
| **L82** | `)` | Menutup pemanggilan `rows.append(...)`. | Penutup **L70**. |
| **L83** | `return rows` | Mengembalikan semua baris produk valid yang berhasil diparsing dari 1 respons JSON API tersebut. | Diterima oleh variabel `items` di **L113**. |
| **L84-L85** | *(2 baris kosong)* | Pemisah PEP 8 antar fungsi. | - |

---

### Bagian 4: Fungsi Utama Crawler & Export — `scrape_klikindomaret_api` (L86 - L162)

| Baris | Kode | Penjelasan (Bahasa Manusia + Istilah Teknis) | Hubungan ke Baris Lain |
|---|---|---|---|
| **L86** | `def scrape_klikindomaret_api(` | Mendefinisikan fungsi orkestrator utama yang menjalankan browser, menangkap API, dan menyimpan file. | Dipanggil oleh entrypoint di **L162**. |
| **L87** | `categories: dict[str, str] | None = None,` | Parameter opsional daftar kategori custom; jika tidak diisi (`None`), script memakai default di **L92**. | Dipakai di **L92**. |
| **L88** | `scroll_times: int = 5,` | Parameter jumlah gerakan scroll ke bawah untuk memicu pemuatan produk tambahan (*lazy load*), default `5` kali. | Dipakai di loop **L140**. |
| **L89** | `headless: bool = False,` | Parameter mode tampilan browser: `False` artinya jendela Chromium terlihat di layar; `True` berarti berjalan tersembunyi. | Dipakai saat launch browser di **L98**. |
| **L90** | `) -> Path | None:` | Menandakan fungsi mengembalikan alamat path dasar file output (`Path`) jika sukses, atau `None` jika tidak ada data. | Sesuai `return None` (**L150**) dan `return base` (**L158**). |
| **L91** | `# ponytail: single-category runs avoid Cloudflare 403 triggered by rapid multi-category navigation` | Catatan keputusan desain: menjelaskan **alasan** kenapa default di **L92** sengaja hanya 1 kategori (karena perpindahan cepat ke kategori ke-2 memicu blokir Cloudflare `403`). | Menjelaskan alasan pilihan default di **L92**. |
| **L92** | `targets = categories or {"Makanan": CATEGORIES["Makanan"]}` | Jika pemanggil tidak memberi `categories`, otomatis hanya mengambil 1 kategori `"Makanan"` dari dictionary `CATEGORIES`. | Memakai **L12** (`CATEGORIES["Makanan"]`) dan **L87**; di-loop di **L122**. |
| **L93** | `results: list[dict] = []` | Wadah utama di memori untuk mengumpulkan seluruh produk dari semua respons API yang tertangkap. | Diisi di **L115**, dicek di **L148**, diubah ke DataFrame di **L154**. |
| **L94** | `seen_ids: set[str] = set()` | Wadah `set` pelacak ID produk yang sudah tersimpan untuk mencegah duplikasi. | Di-reset di **L125**, dikirim ke `parse_products` di **L113**, dicek & diisi di **L48-L50**. |
| **L95** | `current_category = ""` | Variabel status (*state*) yang mencatat nama kategori yang sedang dibuka saat ini agar fungsi callback `on_response()` tahu produk yang datang milik kategori mana. | Dibaca di **L108** & **L113**; diubah nilainya di **L124**. |
| **L96** | *(baris kosong)* | Pemisah sebelum blok `with` Playwright. | - |
| **L97** | `with sync_playwright() as p:` | Menyalakan mesin Playwright menggunakan **context manager** (`with`), yang menjamin seluruh proses driver browser dibersihkan otomatis saat blok selesai atau terjadi error. | Memakai **L6**; variabel `p` dipakai di **L98**. |
| **L98** | `browser = p.chromium.launch(headless=headless)` | Membuka aplikasi browser Chromium baru dengan pengaturan tampil/sembunyi sesuai parameter `headless`. | Memakai **L97** & **L89**; dipakai membuat context di **L99** dan ditutup di **L146**. |
| **L99** | `context = browser.new_context(` | Membuat **browser context** (sesi profil terisolasi seperti jendela Incognito baru tanpa riwayat/cookie lama). | Memakai **L98**; dipakai membuat tab di **L105**. |
| **L100** | `user_agent="Mozilla/5.0 ... Chrome/124.0.0.0 Safari/537.36",` | Menyetel identitas browser (*HTTP User-Agent header*) agar server mengenali browser sebagai Chrome 124 di Windows 10/11 desktop. | Bagian konfigurasi **L99**. |
| **L101** | `viewport={"width": 1280, "height": 800},` | Menyetel resolusi layar browser `1280 x 800` piksel agar tata letak situs yang dimuat adalah tampilan desktop. | Bagian konfigurasi **L99**. |
| **L102** | `geolocation={"latitude": -6.175392, "longitude": 106.827153},` | Menyetel koordinat GPS ke Jakarta Pusat agar Klik Indomaret otomatis mengunci cabang toko Jakarta (`storeCode=TJKT`). | Bekerja bersama izin di **L103**. |
| **L103** | `permissions=["geolocation"],` | Memberi izin akses lokasi secara otomatis pada situs tanpa memunculkan popup browser *"Allow location?"*. | Mengaktifkan koordinat di **L102**. |
| **L104** | `)` | Menutup pembuatan `browser.new_context(...)`. | Penutup **L99**. |
| **L105** | `page = context.new_page()` | Membuka 1 tab baru (*Page*) di dalam sesi browser tersebut. | Memakai **L99**; dipakai di **L120**, **L128**, **L130**, **L136**, **L141**. |
| **L106** | *(baris kosong)* | Pemisah sebelum definisi fungsi callback network. | - |
| **L107** | `def on_response(response):` | Mendefinisikan **callback function** (fungsi yang tidak dipanggil manual, tapi dipanggil otomatis oleh Playwright setiap kali ada balasan HTTP masuk dari server). | Didaftarkan di **L120**; terpicu otomatis selama **L128** dan **L140-L142**. |
| **L108** | `if not current_category or response.status != 200:` | Saringan ke-1: abaikan respons jika belum masuk kategori apa pun atau jika status HTTP bukan `200 OK` (misal `403`, `404`, `302`). | Membaca `current_category` (**L95/L124**). |
| **L109** | `return` | Keluar langsung dari `on_response` tanpa memproses respons yang tidak lolos **L108**. | Bagian dari guard **L108**. |
| **L110** | `if "catalog-xpress/api/webapp/" not in response.url:` | Saringan ke-2: hanya lanjut jika alamat URL respons berasal dari API katalog Klik Indomaret Xpress (mengabaikan gambar, CSS, JS, dan tracker). | Filter lanjutan setelah **L108**. |
| **L111** | `return` | Abaikan respons di luar endpoint katalog Xpress. | Bagian dari guard **L110**. |
| **L112** | `try:` | Membungkus parsing JSON dengan blok penanganan error (`try/except`) karena tidak semua respons dari endpoint tersebut pasti valid JSON atau berisi daftar produk. | Pasangannya `except` di **L117-L118**. |
| **L113** | `items = parse_products(response.json(), current_category, seen_ids)` | Mengubah body respons menjadi objek Python (`response.json()`), lalu memanggil `parse_products()` untuk mengekstrak & menduplikasi produknya. | Memanggil **L35-L83**, membaca **L94** (`seen_ids`) dan **L95/L124** (`current_category`). |
| **L114** | `if items:` | Mengecek apakah dari respons JSON ini ada produk baru yang berhasil diekstrak. | Memeriksa hasil dari **L113**. |
| **L115** | `results.extend(items)` | Menggabungkan seluruh list `items` baru ke bagian belakang list utama `results` (`.extend()` menambah tiap elemen, bukan list di dalam list). | Mengisi `results` (**L93**) dengan hasil **L113**. |
| **L116** | `print(f"  [API HIT] +{len(items)} produk")` | Mencetak progres ke terminal setiap kali satu batch produk tertangkap dari API. | Membaca `items` (**L113**). |
| **L117** | `except Exception:` | Menangkap error tak terduga saat parsing (misal respons ternyata teks kosong/HTML) agar event listener tidak memutus jalannya browser. | Menutup `try` di **L112**. |
| **L118** | `pass` | Sengaja mengabaikan respons non-produk yang gagal di-parse JSON. | Bagian dari **L117**. |
| **L119** | *(baris kosong)* | Pemisah setelah definisi `on_response`. | - |
| **L120** | `page.on("response", on_response)` | **Menghubungkan** fungsi `on_response` ke event `"response"` pada tab `page`. Mulai detik ini, semua lalu lintas respons HTTP pada tab ini akan melewati **L107-L118**. | Menghubungkan **L105** (`page`) dengan **L107** (`on_response`). |
| **L121** | *(baris kosong)* | Pemisah sebelum loop utama kategori. | - |
| **L122** | `for cat_name, cat_url in targets.items():` | Mengulang setiap pasangan `(nama kategori, URL kategori)` di `targets`. | Membaca `targets` (**L92**). |
| **L123** | `print(f"\n--- {cat_name} ---")` | Mencetak header kategori yang sedang diproses ke terminal. | Memakai `cat_name` (**L122**). |
| **L124** | `current_category = cat_name` | Mengaktifkan status `current_category` sehingga `on_response()` mulai mencatat produk di bawah nama kategori ini. | Mengubah **L95**; dibaca di **L108** & **L113**. |
| **L125** | `seen_ids.clear()` | Mengosongkan `seen_ids` setiap pindah kategori baru (agar jika produk sama muncul di 2 kategori berbeda, tetap tercatat di masing-masing kategori). | Mereset **L94**. |
| **L126** | *(baris kosong)* | Pemisah sebelum blok navigasi halaman. | - |
| **L127** | `try:` | Membungkus proses buka halaman & scroll agar jika satu kategori timeout/error, browser tetap bisa ditutup rapi. | Pasangannya `except` di **L143-L144**. |
| **L128** | `resp = page.goto(cat_url, wait_until="domcontentloaded", timeout=60000)` | Mengarahkan tab browser ke `cat_url`. `wait_until="domcontentloaded"` berarti lanjut segera setelah kerangka HTML selesai dimuat (maksimal tunggu `60000 ms` = `60 s`). Saat halaman mulai memuat API produknya, listener **L107** langsung ikut terpicu. | Memakai **L105**, **L122**; memicu **L107**; hasilnya disimpan ke `resp` untuk **L129**. |
| **L129** | `status = resp.status if resp else 0` | Mengambil kode status HTTP halaman (misal `200` atau `403`); jika `resp` kosong, beri nilai `0`. | Membaca `resp` (**L128**); dipakai di **L130-L131**. |
| **L130** | `print(f"  [HTTP] {status} | {page.url}")` | Mencetak status HTTP dan URL akhir (`page.url` berguna untuk melihat jika terjadi *redirect* ke halaman lain). | Memakai **L129** & **L105**. |
| **L131** | `if status == 403:` | Deteksi blokir keamanan: `403 Forbidden` menandakan server/Cloudflare menolak akses (misal halaman verifikasi anti-bot). | Memeriksa **L129**. |
| **L132** | `print("  [BLOCKED] Terhenti pada HTTP 403 (anti-bot challenge).")` | Memberi informasi jelas ke pengguna bahwa proses terblokir proteksi anti-bot. | Jalan jika **L131** True. |
| **L133** | `break` | Langsung keluar dari loop `targets` (**fail-fast**) tanpa memaksa menabrak kategori lain atau mencoba bypass. | Menghentikan loop **L122** dan lanjut ke **L146**. |
| **L134** | *(baris kosong)* | Pemisah setelah pengecekan `403`. | - |
| **L135** | `time.sleep(4)` | Memberi jeda `4` detik agar JavaScript halaman selesai menjalankan request API awal dan merender elemen (termasuk popup jika ada). | Memakai **L1** (`time`); memberi waktu bagi **L107** menangkap batch API pertama. |
| **L136** | `close_btn = page.locator("button:has-text('Tutup'), button[aria-label='Close'], .modal-close").first` | Mencari tombol penutup popup/modal jika muncul (memilih elemen pertama yang cocok dari 3 kemungkinan CSS/text selector). | Memakai **L105**; dicek di **L137**. |
| **L137** | `if close_btn.is_visible(timeout=1500):` | Mengecek dalam waktu maks `1500 ms` (`1.5 s`) apakah tombol tutup modal itu benar-benar terlihat di layar. | Memeriksa **L136**. |
| **L138** | `close_btn.click()` | Jika modal terlihat, klik tombol tutupnya agar tidak menghalangi scroll halaman. | Jalan jika **L137** True. |
| **L139** | *(baris kosong)* | Pemisah sebelum loop scroll. | - |
| **L140** | `for _ in range(scroll_times):` | Mengulang gerakan scroll sebanyak `scroll_times` (default `5` kali). Tanda `_` dipakai karena nomor iterasinya tidak dibutuhkan. | Memakai **L88** (`scroll_times`). |
| **L141** | `page.mouse.wheel(0, 2500)` | Menggulir roda mouse secara vertikal ke bawah sejauh `2500` piksel (`delta_x=0, delta_y=2500`) untuk memicu **lazy load** produk berikutnya dari server. | Memakai **L105**; memicu XHR baru yang ditangkap **L107**. |
| **L142** | `time.sleep(2)` | Jeda `2` detik di setiap scroll agar respons JSON dari server sempat datang dan selesai diproses oleh `on_response()`. | Memakai **L1** (`time`); memberi waktu bagi **L107**. |
| **L143** | `except Exception as exc:` | Menangkap error navigasi/timeout yang terjadi di blok `try` **L127-L142** dan menyimpannya ke variabel `exc`. | Menutup `try` **L127**. |
| **L144** | `print(f"  [ERROR] {cat_name}: {exc}")` | Mencetak pesan error kategori secara jelas ke terminal. | Memakai **L122** & **L143**. |
| **L145** | *(baris kosong)* | Pemisah sebelum menutup browser. | - |
| **L146** | `browser.close()` | Menutup jendela Chromium setelah seluruh target selesai (atau terhenti karena `403`) agar memori RAM langsung dibebaskan. | Menutup `browser` dari **L98**. |
| **L147** | *(baris kosong)* | Pemisah antara tahap crawling (di dalam `with`) dan tahap export data. | - |
| **L148** | `if not results:` | Guard anti file kosong: mengecek apakah list `results` masih kosong (`0` produk terkumpul). | Memeriksa `results` (**L93** / **L115**). |
| **L149** | `print("\n0 produk terkumpul; file output tidak dibuat.")` | Memberi tahu pengguna bahwa tidak ada data yang disimpan. | Jalan jika **L148** True. |
| **L150** | `return None` | Mengakhiri fungsi lebih awal tanpa menulis file CSV/Excel kosong. | Sesuai return type **L90**. |
| **L151** | *(baris kosong)* | Pemisah sebelum tahap penulisan file. | - |
| **L152** | `OUTPUT_DIR.mkdir(parents=True, exist_ok=True)` | Membuat folder `crawler/data` otomatis bila belum ada (`parents=True` membuat folder induk bila perlu; `exist_ok=True` mencegah error bila folder sudah ada). | Memakai `OUTPUT_DIR` (**L8**). |
| **L153** | `base = OUTPUT_DIR / f"klikindomaret_api_{datetime.now().strftime('%Y%m%d_%H%M%S')}"` | Menyusun nama file dasar dengan stempel waktu unik (misal `.../data/klikindomaret_api_20261126_225238`) agar file run baru tidak menimpa file run sebelumnya. | Memakai **L8** (`OUTPUT_DIR`) dan **L2** (`datetime`); dipakai di **L155-L158**. |
| **L154** | `df = pd.DataFrame(results)` | Mengubah list of dictionary `results` menjadi tabel terstruktur (**pandas DataFrame**) dengan 9 kolom otomatis sesuai key di **L72-L80**. | Memakai **L5** (`pd`) dan **L93** (`results`); dipakai di **L155-L157**. |
| **L155** | `df.to_csv(f"{base}.csv", index=False, encoding="utf-8-sig")` | Mengekspor tabel ke CSV. `index=False` membuang kolom nomor baris bawaan pandas (`0, 1, 2...`). `encoding="utf-8-sig"` menyisipkan BOM agar Microsoft Excel Windows membaca karakter khusus tanpa rusak. | Memakai **L153** & **L154**. |
| **L156** | `df.to_excel(f"{base}.xlsx", index=False)` | Mengekspor tabel yang sama ke format workbook Microsoft Excel (`.xlsx`, memakai library `openpyxl` di belakang layar). | Memakai **L153** & **L154**. |
| **L157** | `print(f"\nSelesai: {len(df)} produk -> {base}.csv & .xlsx")` | Menampilkan ringkasan total baris yang tersimpan beserta alamat filenya. | Memakai **L153** & **L154**. |
| **L158** | `return base` | Mengembalikan path dasar file hasil simpan (berguna bila suatu hari fungsi ini di-import dan dipanggil oleh script lain/pipeline). | Memakai **L153**; sesuai return type **L90**. |
| **L159-L160** | *(2 baris kosong)* | Pemisah PEP 8 sebelum blok entrypoint. | - |
| **L161** | `if __name__ == "__main__":` | Guard standar Python: kode di bawahnya hanya berjalan jika file ini dieksekusi langsung (`python scrape_klikindomaret_api.py`), dan **tidak** berjalan otomatis bila file ini hanya di-`import` oleh script lain (misal unit test). | Mengontrol **L162**. |
| **L162** | `scrape_klikindomaret_api()` | Menjalankan fungsi utama dengan seluruh nilai default (`Makanan`, `scroll_times=5`, `headless=False`). | Memanggil **L86-L158**. |
