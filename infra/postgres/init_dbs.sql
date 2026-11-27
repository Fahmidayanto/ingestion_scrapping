-- Inisialisasi database, schema, dan tabel raw defensif saat PostgreSQL pertama kali menyala
CREATE DATABASE superset;
CREATE DATABASE airflow;

\connect bfi_finance
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;

CREATE TABLE IF NOT EXISTS raw.klikindomaret_products (
    record_id TEXT PRIMARY KEY,
    platform TEXT NOT NULL,
    kategori TEXT NOT NULL,
    nama_produk TEXT NOT NULL,
    price NUMERIC(12, 2) NOT NULL,
    original_price NUMERIC(12, 2) NOT NULL,
    discount TEXT NOT NULL,
    detail_produk TEXT,
    url TEXT,
    source_url TEXT NOT NULL,
    crawler_version TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    raw_payload JSONB NOT NULL,
    crawled_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS raw.tokopedia_products (
    record_id TEXT PRIMARY KEY,
    platform TEXT NOT NULL,
    kategori TEXT NOT NULL,
    nama_produk TEXT NOT NULL,
    price NUMERIC(12, 2) NOT NULL,
    original_price NUMERIC(12, 2) NOT NULL,
    discount TEXT NOT NULL,
    detail_produk TEXT,
    url TEXT,
    source_url TEXT NOT NULL,
    crawler_version TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    raw_payload JSONB NOT NULL,
    crawled_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_klikindomaret_products_crawled_at ON raw.klikindomaret_products (crawled_at);
CREATE INDEX IF NOT EXISTS idx_tokopedia_products_crawled_at ON raw.tokopedia_products (crawled_at);
