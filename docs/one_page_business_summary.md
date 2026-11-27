# One-Page Executive Summary: Analisis Harga Kompetitor Online Grocery

**Tanggal Snapshot:** 27 November 2026 (Wilayah Referensi: Jakarta Pusat)  
**Cakupan Data:** `781` observasi harga live (`537` Tokopedia, `244` Klik Indomaret) lintas `3` kategori (`Food`, `Body Care`, `Home Care`) yang diproses melalui pipeline `raw -> silver -> gold` (`dbt Core`, `67/67` tes kualitas data lulus).

---

## 1. Temuan Utama Bisnis

### A. Platform Termurah & Indeks Harga (*Price Index*)
- Pada level perbandingan **Brand + Kategori yang sama (`4` pasangan non-bundle lintas platform)**, **Tokopedia lebih murah rata-rata** dibanding Klik Indomaret:
  - **Tokopedia:** Price Index **`85.42`** (rata-rata `Rp 15.189,76`, sekitar `14.58%` di bawah rata-rata pasar).
  - **Klik Indomaret:** Price Index **`114.58`** (rata-rata `Rp 26.525,00`, sekitar `14.58%` di atas rata-rata pasar).
- Pada level **Exact SKU (`brand + varian + pack_size` identik)**, ditemukan **`0` irisan persis** karena perbedaan ukuran kemasan eksklusif per channel (contoh: *Super Pell 760 mL* di Klik Indomaret vs *Super Pell 770 mL* di Tokopedia) serta perbedaan katalog Xpress vs marketplace.

### B. Kedalaman & Frekuensi Diskon per Kategori dan Platform

| Platform | Kategori | Observasi | Frekuensi Diskon | Rata-Rata Diskon (Item Diskon) | Maks Diskon | Rata-Rata Potongan (Rp) |
|---|---|---:|---:|---:|---:|---:|
| Tokopedia | Food | 179 | `96.09%` | `38.73%` | `99.00%` | `Rp 42.779` |
| Tokopedia | Body Care | 179 | `92.18%` | `71.76%` | `99.14%` | `Rp 32.407` |
| Tokopedia | Home Care | 179 | `79.33%` | `68.27%` | `99.30%` | `Rp 52.313` |
| Klik Indomaret | Food / Body Care / Home Care | 244 | `0.00%` | `0.00%` | `0.00%` | `Rp 0` |

- **Insight:** Tokopedia sangat agresif menggunakan strategi harga coret (*high-low pricing*, frekuensi diskon `79%` s/d `96%`), sedangkan Klik Indomaret Xpress menampilkan harga katalog tetap (*everyday fixed pricing*, `0%` harga coret pada snapshot ini).

### C. Produk dengan Disparitas / Sebaran Harga (*Price Dispersion*) Terbesar
Variasi harga antar penjual (*intra-platform* di Tokopedia untuk SKU tunggal non-bundle dengan ukuran kemasan terstandardisasi) sangat lebar:
1. **Minyak Goreng Bimoli 1 Liter (`1000ml`, Food):** `Rp 250` s/d `Rp 15.000` (spread `Rp 14.750` / `5900%`, `5` observasi).
2. **Pond's Bright Miracle Facial Foam (`100g`, Body Care):** `Rp 2.999` s/d `Rp 75.000` (spread `Rp 72.001` / `2400.83%`, `12` observasi).
3. **Super Pell Pembersih Lantai Cherry Rose (`770ml`, Home Care):** `Rp 252` s/d `Rp 2.900` (spread `Rp 2.648` / `1050.79%`, `3` observasi).
4. **Beras Raja Platinum (`5000g`, Food):** `Rp 19.940` s/d `Rp 94.000` (spread `Rp 74.060` / `371.41%`, `2` observasi).

### D. Frekuensi Perubahan Harga & Pola Hari dalam Seminggu
- Saat ini baru tersedia **`1` hari observasi penuh** (`Friday`, `27 November 2026`, `560` baris pasangan SKU-platform-hari), sehingga `comparable_day_pairs = 0` dan `price_change_events = 0`.
- Query `04_price_change_frequency_dow.sql` sudah aktif menggunakan `LAG()` dan `gold.dim_date`; metrik perubahan harga harian & pola hari dalam seminggu akan terisi otomatis begitu pipeline berjalan selama `>= 7` hari berturut-turut.

---

## 2. Rekomendasi Praktis untuk Strategi Harga XYZ
1. **Gunakan Median (Bukan Rata-Rata) sebagai Acuan Harga:** Tingginya outlier promo ekstrem (`Rp 250` - `Rp 500`) di Tokopedia membuat rata-rata pasar terdistorsi; model rekomendasi kita (`fct_price_recommendation`) menggunakan **median kompetitor minus `3%`** dengan **margin floor `95%` dari harga minimum** agar aman dari perang harga semu.
2. **Tentukan Posisi Harga Berbeda per Kategori:** Untuk *Body Care* dan *Home Care*, harga kompetitor marketplace sangat fluktuatif karena promo penjual — gunakan promo berkala ketimbang menurunkan harga dasar permanen.

---

## 3. Catatan Penting (*Caveats*) & Keterbatasan Data
1. **Distorsi Promo Ekstrem Marketplace:** Sebagian harga sangat rendah di Tokopedia (`Rp 250` - `Rp 1.000`, diskon hingga `99.3%`) merupakan harga subsidi pengguna baru, flash sale kuota terbatas, atau variasi SKU kecil dalam satu listing.
2. **Cakupan Waktu Baru `1` Hari:** Analisis volatilitas harga & pola hari dalam seminggu membutuhkan minimal `7-14` hari jadwal batch crawling harian agar signifikan secara statistik.
3. **Blibli Terblokir Anti-Bot & Perbedaan Katalog:** Blibli memblokir sesi otomatis (*"Ada aktivitas yang tidak biasa"*), sementara Klik Indomaret Xpress menggunakan gramasi khusus minimarket (`760ml` vs `770ml`), membatasi kecocokan SKU eksak tanpa perluasan `product_mapping_seed.csv` atau crawling katalog toko resmi Unilever.
4. **Cakupan Wilayah Tunggal:** Seluruh data diambil dengan koordinat **Jakarta Pusat** sehingga belum mencerminkan selisih harga regional luar Jawa.
