# Competitor Price Analytics & Pricing Recommendation Platform

Platform analitik harga kompetitor end-to-end untuk ritel grosir daring Indonesia: mulai dari ingesti data (*Playwright network interception*), pemodelan lakehouse `raw -> silver -> gold` menggunakan **dbt Core**, analisis bisnis, dashboard **Apache Superset**, batch pricing recommendation, **FastAPI** dengan autentikasi API Key + RBAC, hingga orkestrasi **Apache Airflow** dan **GitHub Actions CI**.

---

## 1. Arsitektur Sistem

![Competitor Price Analytics & Pricing Recommendation Platform](docs/assets/Competitor%20Price%20Analytics%20Architecture.png)

---

## 2. Cara Menjalankan Secara Lokal

### Prasyarat
- Docker Desktop + Docker Compose v2 (`docker compose`)
- Opsional untuk menjalankan target pintas: `make` (GNU Make)

### A. Menjalankan Full Stack (Satu Perintah)
```bash
cp .env.example .env
# Edit password & API keys di .env (jangan commit .env)
docker compose up --build -d
```
Atau menggunakan `Makefile`:
```bash
make up
```

### B. Menjalankan Tiap Tahapan Secara Individual (`Makefile`)
| Perintah | Fungsi |
|---|---|
| `make crawl` | Menjalankan crawler Klik Indomaret + Tokopedia ke schema `raw` |
| `make crawl-klik` / `make crawl-tokped` | Menjalankan satu sumber crawler secara terpisah |
| `make dbt` | Menjalankan `dbt seed`, `dbt run`, `dbt snapshot`, dan `dbt test` |
| `make dbt-freshness` | Mengecek kesegaran data mentah (`warn 24h`, `error 72h`) |
| `make recommend` | Menjalankan ulang batch pricing recommendation (`gold.fct_price_recommendation`) |
| `make api` | Menyalakan FastAPI (`http://localhost:8000/docs`) |
| `make superset` & `make superset-provision` | Menyalakan Superset (`http://localhost:8088`) & mendaftarkan 4 dataset `gold` + 7 chart dashboard otomatis |
| `make airflow` | Menyalakan Airflow Webserver (`http://localhost:8080`) & Scheduler |
| `make down` / `make clean` | Menghentikan container / menghapus volume lokal |

### C. Akses Layanan Lokal
| Layanan | URL / Port | Catatan Kredensial |
|---|---|---|
| FastAPI + Swagger UI | `http://localhost:8000/docs` | Header `X-API-Key` (`ANALYST_API_KEY` / `ADMIN_API_KEY` di `.env`, default lokal: `dev-analyst-key` / `dev-admin-key`) |
| Apache Superset | `http://localhost:8088` | `SUPERSET_ADMIN_USER` / `SUPERSET_ADMIN_PASSWORD` di `.env` (default lokal: `admin` / `admin`) |
| Apache Airflow | `http://localhost:8080` | `AIRFLOW_ADMIN_USER` / `AIRFLOW_ADMIN_PASSWORD` di `.env` (default lokal: `admin` / `admin`) |
| PostgreSQL 16 | `localhost:5433` (DB: `bfi_finance`) | `POSTGRES_USER` / `POSTGRES_PASSWORD` di `.env` (default lokal: `dbt_user`) |

### D. Contoh Pemanggilan API & RBAC
```bash
# 1. Read-only sebagai Analyst (200 OK)
curl -H "X-API-Key: dev-analyst-key" "http://localhost:8000/api/v1/products?category=Food&limit=5"
curl -H "X-API-Key: dev-analyst-key" "http://localhost:8000/api/v1/prices?platform=tokopedia&limit=5"
curl -H "X-API-Key: dev-analyst-key" "http://localhost:8000/api/v1/recommendations?limit=5"

# 2. Analyst mencoba trigger batch -> ditolak RBAC (403 Forbidden)
curl -X POST -H "X-API-Key: dev-analyst-key" "http://localhost:8000/api/v1/recommendations/run"

# 3. Admin memicu batch pricing recommendation -> sukses (200 OK)
curl -X POST -H "X-API-Key: dev-admin-key" -H "Content-Type: application/json" \
  -d '{"discount_below_median_pct":3.0,"margin_floor_pct":95.0,"model_version":"api_batch_v1.0"}' \
  "http://localhost:8000/api/v1/recommendations/run"
```

---

## 3. Dimensional Model (ERD & Fact Grains)

```text
+-------------------------------+       +----------------------------------------+
|       dim_product_master      |       |        fct_product_price_daily         |
+-------------------------------+       +----------------------------------------+
| PK master_product_id (TEXT)   |<--+   | PK record_id (TEXT, SHA-256)           |
|    canonical_name             |   +---| FK master_product_id                   |
|    category                   |   |   | FK platform_id                         |---+
|    brand                      |   |   | FK date_key (INT YYYYMMDD)             |---+--+
|    pack_size_label            |   |   |    crawl_date, is_bundle               |   |  |
|    is_bundle                  |   |   |    price, original_price               |   |  |
|    platform_count             |   |   |    discount_amount, discount_pct       |   |  |
|    observation_count          |   |   |    product_name, product_url           |   |  |
+-------------------------------+   |   |    crawled_at (TIMESTAMPTZ)            |   |  |
                                    |   +----------------------------------------+   |  |
+-------------------------------+   |                                                |  |
|   fct_price_recommendation    |   |   +----------------------------------------+   |  |
+-------------------------------+   |   |              dim_platform              |   |  |
| PK recommendation_id (TEXT)   |   |   +----------------------------------------+   |  |
| FK master_product_id          |---+   | PK platform_id (TEXT)                  |<--+  |
| FK date_key (INT YYYYMMDD)    |---+   |    platform_name, channel_type         |      |
|    recommendation_date        |   |   +----------------------------------------+      |
|    competitor_min_price       |   |                                                   |
|    competitor_median_price    |   |   +----------------------------------------+      |
|    competitor_max_price       |   |   |                dim_date                |      |
|    recommended_price          |   |   +----------------------------------------+      |
|    model_version              |   +-->| PK date_key (INT YYYYMMDD)             |<-----+
|    generated_at (TIMESTAMPTZ) |       |    full_date, day_name, day_of_week    |
+-------------------------------+       |    is_weekend, week_of_year, month     |
                                        +----------------------------------------+
```

### Granularitas (*Grain*) Eksplisit
| Tabel Fakta / Snapshot | Grain (1 Baris Merepresentasikan) | Strategi Materialisasi |
|---|---|---|
| `gold.fct_product_price_daily` | 1 observasi produk unik per `platform_id` per `crawl_date` (`record_id`) | **Incremental (`merge`)** pada `unique_key='record_id'` dengan filter `crawled_at > MAX(crawled_at)` |
| `gold.fct_price_recommendation` | 1 rekomendasi harga per `master_product_id` per `date_key` per `model_version` (`recommendation_id`) | Batch table (dbt & FastAPI admin trigger idempoten via `ON CONFLICT DO UPDATE`) |
| `silver.snap_product_master` | 1 versi atribut produk kanonikal dalam rentang waktu (`dbt_valid_from` s.d. `dbt_valid_to`) | **SCD Type 2** (`strategy='check'` pada `canonical_name`, `category`, `brand`, `pack_size_label`, `is_bundle`) |

---

## 4. Pemetaan Arsitektur ke Lakehouse Produksi

![Lakehouse Architecture for Price Analytics](docs/assets/Lakehouse%20Architecture%20for%20Price%20Analytics.png)

Desain schema PostgreSQL `raw -> silver -> gold` pada repositori ini dirancang 1-to-1 agar langsung dapat dipetakan ke produksi berbasis Object Storage + Open Table Format:

| Lapisan Lokal (PostgreSQL + dbt) | Padanan Lakehouse Produksi | Karakteristik & Tata Kelola |
|---|---|---|
| `raw.*` (append-only JSONB + `payload_hash`) | **S3 / GCS / OSS (`s3://lake/bronze/`)** format Parquet/Iceberg, partisi `dt=YYYY-MM-DD/platform=...` | Immutable landing zone, schema-on-read, audit trail penuh untuk replay |
| `silver.*` (cleaning, regex pack size, matching, SCD2) | **Apache Iceberg / Delta Lake (`s3://lake/silver/`)** dikelola Spark/dbt-trino/Glue Catalog | ACID `MERGE INTO`, schema evolution aman, time-travel untuk SCD2 |
| `gold.*` (Star Schema + incremental facts) | **Apache Iceberg / Warehouse Serving (`s3://lake/gold/` + Athena/Trino/Redshift)** | Z-order/clustering pada `(category, brand, date_key)` untuk latency BI & API rendah |

---

## 5. Pendekatan Product Matching & Keputusan Rancangan

### Pendekatan Product Matching (`silver.int_products_matched`)
1. **Normalisasi nama & satuan:** membersihkan teks promosi, mengonversi harga teks (`Rp 12.500`) menjadi numerik, dan mengekstrak ukuran kemasan menggunakan PostgreSQL POSIX regex dengan batas kata `\y` (konversi ke satuan kanonikal `g`, `ml`, `pcs`, `sheet` untuk tisu/wipes/kapas, `watt`, `cm`, `mm`). Cakupan ekstraksi kemasan mencapai **94.76% (`741/782` baris)**.
2. **Brand Alias Seed:** menggunakan `dbt_transforms/seeds/product_mapping_seed.csv` (`20` pemetaan alias seperti `pond's -> ponds`, `super pel`/`superpell -> super pell`, `so klin`, `le minerale`, `wall's -> walls`) agar nama brand konsisten lintas platform.
3. **Kunci Kanonikal & Flag Bundle:** membentuk `canonical_key = brand | 3 kata inti | pack_size_label | single/bundle`, serta flag `is_bundle` untuk memisahkan paket grosir/isi banyak dari SKU satuan saat analisis indeks harga.
4. **Keterbatasan Matching:** Pada snapshot data aktual (`782` observasi, `559` SKU kanonikal), overlap exact SKU lintas platform masih `0` karena perbedaan ukuran kemasan eksklusif antar kanal (contoh: Super Pell `760ml` di Klik Indomaret Xpress vs `770ml` di Tokopedia). Oleh karena itu, analisis indeks harga di Bagian 3 menyediakan dua tingkat pembandingan: **Exact SKU** dan **Brand + Category** (`4` grup pembanding langsung).

### Keputusan Rancangan Utama & Trade-Offs
| Area | Keputusan | Alasan & Trade-Off |
|---|---|---|
| Ingesti Data | Network JSON interception via Playwright (bukan DOM HTML scraping) | Jauh lebih stabil terhadap perubahan CSS class; dilengkapi `crawler/config/crawler_config.yaml` (`field_fallbacks`) + validasi Pydantic + threshold alert `min_parse_success_rate: 0.90`. |
| Pemisahan Tabel Raw | Tabel terpisah per sumber (`raw.klikindomaret_products`, `raw.tokopedia_products`) | Menjaga isolasi kontrak JSON mentah per platform (*schema isolation*) sebelum diselaraskan di `silver`. |
| Autentikasi API | API Key (`X-API-Key`) + RBAC 2 peran (`analyst`, `admin`) via `hmac.compare_digest` | Ringkas, tanpa overhead tabel user/JWT server untuk kebutuhan service-to-service & take-home, namun tetap tegas memisahkan akses baca dan trigger batch (`401` / `403`). |
| Satu Instance Postgres | 1 container `postgres:16-alpine` untuk 3 DB (`bfi_finance`, `superset`, `airflow`) | Menghemat RAM lokal saat `docker compose up`; di lingkungan produksi masing-masing workload dapat dipisah ke instance PostgreSQL terkelola terpisah. |

### Dokumentasi Kendala Anti-Bot (Transparansi Sumber Data)
- **Blibli:** Pengujian live via Playwright pada `crawler/src/scrape_blibli_api.py` secara konsisten mengembalikan halaman verifikasi anti-bot (`HTTP 200 OK` dengan pesan *"Ada aktivitas yang tidak biasa. Coba lagi nanti, ya."*). Sesuai etika scraping dan prinsip keamanan, **tidak dilakukan bypass CAPTCHA/anti-bot dan tidak dibuat data tiruan (mock)**. Dokumentasi lengkap alur & respons terdapat di [docs/crawler_scraping/flow_blibli_api.md](docs/crawler_scraping/flow_blibli_api.md) (bukti tangkapan layar: [docs/assets/debug_blibli.png](docs/assets/debug_blibli.png)).
- **Klik Indomaret:** Endpoint pencarian `/search?keyword=...` diblokir Cloudflare (`403 Forbidden`) pada sesi otomasi. Crawler menggunakan endpoint kategori publik Xpress (`/xpress/category/...`) dengan eksekusi terpisah 1 kategori per proses (`Food: 82`, `Body Care: 62`, `Home Care: 100`, total `244` produk; juga berjalan stabil di dalam Docker Linux headless).
- **Tokopedia:** Berjalan lancar baik dari Windows maupun di dalam Docker Linux headless (`538` produk di 9 brand). Edge Akamai Tokopedia menolak fingerprint browser headless default (`ERR_HTTP2_PROTOCOL_ERROR` / timeout 0 byte), sehingga crawler mengirim Chrome User-Agent + Client Hints (`sec-ch-ua*`) dan menyembunyikan `navigator.webdriver`, ditambah retry dengan backoff 3x. Jika suatu batch tetap kosong, crawler keluar dengan exit code `99` sehingga task Airflow ditandai `SKIPPED` dan `dbt` tetap berjalan.

---

## 6. Deliverables & Tautan Dokumen Pendukung

| Deliverable | Lokasi File / Instruksi |
|---|---|
| Ringkasan Bisnis 1 Halaman (Bagian 3) | [docs/one_page_business_summary.md](docs/one_page_business_summary.md) |
| Dokumentasi Alur & Bedah Crawler | [docs/crawler_scraping/](docs/crawler_scraping/) |
| Query Analisis SQL (Bagian 3) | [dbt_transforms/analyses/](dbt_transforms/analyses/) (`01` s.d. `04`) |
| Dashboard Apache Superset (Bagian 4) | [dashboard/superset/README.md](dashboard/superset/README.md), [bfi_dashboard_export.zip](dashboard/superset/bfi_dashboard_export.zip), & [queries/](dashboard/superset/queries/) |
| Grafik Silsilah Data (*dbt Docs Lineage*) | [docs/assets/dbt_lineage_graph.png](docs/assets/dbt_lineage_graph.png) — atau jalankan `cd dbt_transforms && dbt docs generate --profiles-dir . && dbt docs serve --profiles-dir . --port 8085` |
| Orkestrasi Airflow DAG (Bagian 7 Bonus) | [orchestration/airflow/dags/bfi_price_pipeline_dag.py](orchestration/airflow/dags/bfi_price_pipeline_dag.py) |
| CI GitHub Actions (Bagian 7 Bonus) | [.github/workflows/ci.yml](.github/workflows/ci.yml) (ruff lint + 12 unit tests + dbt build dengan `sample_raw_seed.sql`) |

### Grafik Silsilah Data (*dbt Docs Lineage Graph*)

![dbt Docs Lineage Graph (raw -> silver -> gold)](docs/assets/dbt_lineage_graph.png)

### Tangkapan Layar Dashboard (*Apache Superset — Gold Layer*)

![Apache Superset Dashboard - BFI Competitor Price Analytics](docs/assets/superset_dashboard.png)

---

## 7. Keterbatasan yang Diketahui & Pengembangan Lanjutan

### Keterbatasan Saat Ini
1. **Data historis baru 1 hari (`2026-11-27`):** tren perubahan harga harian dan pola hari dalam seminggu baru bisa terlihat setelah crawler harian berjalan beberapa hari.
2. **Sumber aktif 2 platform (Klik Indomaret & Tokopedia):** Blibli diblokir anti-bot sehingga tidak dimasukkan; selain itu overlap exact SKU masih rendah karena variasi kemasan antar platform.
3. **Rekomendasi harga masih rule-based sederhana:** hanya menghitung dari harga kompetitor (`GREATEST(median * 0.97, min * 0.95)`) tanpa data harga modal (HPP) internal.

### Rencana Pengembangan Sederhana
1. **Jalankan crawl harian selama minimal 7-14 hari** lewat Airflow agar tren diskon dan pola perubahan harga per hari dalam seminggu terisi penuh.
2. **Perkaya `product_mapping_seed.csv` & aturan pencocokan** secara bertahap untuk menambah jumlah SKU yang cocok lintas platform.
3. **Tambahkan `dim_seller` di lapisan `gold`:** memisahkan nama toko, kota, dan flag `is_official_store` (dari `product_detail` di `silver`) untuk membedakan harga *Official Store* vs reseller di marketplace seperti Tokopedia.
4. **Tambahkan tabel harga modal (HPP) internal** sebagai batas bawah margin pada `fct_price_recommendation` dan aktifkan notifikasi sederhana (email/Slack) saat `parse_success_rate < 0.90`.

---

## 8. Catatan Penggunaan Asisten AI

Asisten AI (Antigravity) digunakan sebagai pasangan kolaborasi teknis selama pengerjaan untuk membantu penyusunan struktur proyek, boilerplate konfigurasi Docker/Airflow/CI, penulisan test, dan dokumentasi. Seluruh crawler live, pemodelan dbt (`67/67` checks), query analisis SQL, endpoint FastAPI + RBAC, dan query dashboard telah dijalankan serta diverifikasi langsung terhadap database PostgreSQL lokal dengan data riil.
