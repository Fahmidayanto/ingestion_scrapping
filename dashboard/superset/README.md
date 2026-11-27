# Apache Superset Dashboard — BFI Competitor Price Analytics

Dashboard analitis yang berjalan di Docker Compose (`http://localhost:8088`) dan membaca **secara eksklusif dari schema `gold`** pada database `bfi_finance`.

## 1. Struktur 4 Panel Operasional

```text
+-----------------------------------------------------------------------+
|  BFI COMPETITOR PRICE ANALYTICS (Schema: gold)                        |
|  Filter Global: category | brand | platform_name | crawl_date         |
+-----------------------------------+-----------------------------------+
| [Panel 4] Pipeline Freshness      | [Panel 2] Tren & Kedalaman Diskon |
| - Last Crawled At per Platform    | - Discount Frequency (%)          |
| - Record Count & Unique SKUs      | - Avg & Max Discount Depth (%)    |
| - Status: HEALTHY <=24h / WARN/STALE | - Breakdown Category x Platform|
+-----------------------------------+-----------------------------------+
| [Panel 1] Perbandingan Harga Antar Platform                           |
| - Grouped Bar / Table: Avg, Median, Min, Max Price (IDR)              |
| - Filter default: is_bundle = FALSE                                   |
+-----------------------------------------------------------------------+
| [Panel 3] Rekomendasi Harga vs Kompetitor Saat Ini                    |
| - Bullet / Bar Chart: Competitor Min, Median, Max vs Recommended (IDR)|
| - Kolom audit: delta_vs_median_pct, pricing_rule_applied, model_ver   |
+-----------------------------------------------------------------------+
```

## 2. Daftar Query Dataset (`gold` Only)

| Panel | File SQL | Tipe Chart Disarankan | Metrik Utama & Unit |
|---|---|---|---|
| 1. Perbandingan Harga | [01_price_comparison_by_platform.sql](queries/01_price_comparison_by_platform.sql) | Grouped Bar Chart + Table | `avg_price_idr`, `median_price_idr` (IDR) |
| 2. Tren & Kedalaman Diskon | [02_discount_trends_by_category_platform.sql](queries/02_discount_trends_by_category_platform.sql) | Mixed Time-Series / Bar | `discount_frequency_pct` (%), `avg_discount_depth_pct` (%) |
| 3. Rekomendasi vs Kompetitor | [03_recommendation_vs_competitor_price.sql](queries/03_recommendation_vs_competitor_price.sql) | Comparison Bar + Table | `recommended_price_idr`, `competitor_median_idr` (IDR), `delta_vs_median_pct` (%) |
| 4. Pipeline Freshness & Health | [04_pipeline_freshness_health.sql](queries/04_pipeline_freshness_health.sql) | Big Number + Status Table | `record_count`, `hours_since_last_crawl` (jam), `freshness_status` |

## 3. Cara Reproduksi Cepat (Otomatis)

1. Jalankan stack Superset via Docker Compose:
   ```bash
   make superset
   ```
2. Tunggu `http://localhost:8088/health` merespons `200 OK`, lalu jalankan script provisioning:
   ```bash
   python dashboard/superset/provision_superset.py
   ```
3. Script akan mendaftarkan koneksi `BFI Finance Gold (PostgreSQL)`, 4 virtual SQL dataset dari folder `queries/`, dan dashboard `BFI Competitor Price Analytics`.

## 4. Cara Reproduksi Manual di Superset UI

1. Login ke `http://localhost:8088` menggunakan kredensial `SUPERSET_ADMIN_USER` / `SUPERSET_ADMIN_PASSWORD` dari `.env`.
2. Buka **Settings -> Database Connections -> + Database -> PostgreSQL** dan masukkan SQLAlchemy URI:
   ```text
   postgresql+psycopg2://dbt_user:<POSTGRES_PASSWORD>@postgres:5432/bfi_finance
   ```
3. Buka **SQL -> SQL Lab**, jalankan masing-masing 4 file di `dashboard/superset/queries/`, lalu klik **Save -> Save dataset**.
4. Buat 4 chart sesuai tabel di Bagian 2 dan masukkan ke dashboard **BFI Competitor Price Analytics**.
5. Untuk mengekspor bundle definisi dashboard dari container yang sedang berjalan:
   ```bash
   docker exec bfi-superset superset export-dashboards -f /tmp/bfi_dashboard_export.zip
   docker cp bfi-superset:/tmp/bfi_dashboard_export.zip ./dashboard/superset/bfi_dashboard_export.zip
   ```
