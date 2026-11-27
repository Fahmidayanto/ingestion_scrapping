-- Sample dataset deterministik untuk CI GitHub Actions (tanpa memukul website live)
CREATE SCHEMA IF NOT EXISTS raw;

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

INSERT INTO raw.klikindomaret_products VALUES
('ci_klik_1', 'Klik Indomaret', 'Food', 'Bango Kecap Manis Pouch 520mL', 24500.00, 26500.00, '8%', 'Kecap manis kedelai hitam', 'https://www.klikindomaret.com/xpress/bango-520ml', 'https://www.klikindomaret.com/xpress/category/makanan', '1.0.0', repeat('a', 64), '{"productId": 101}'::jsonb, NOW()),
('ci_klik_2', 'Klik Indomaret', 'Body Care', 'Pepsodent Pasta Gigi White 225G', 19500.00, 19500.00, '0%', 'Pasta gigi pencegah berlubang', 'https://www.klikindomaret.com/xpress/pepsodent-225g', 'https://www.klikindomaret.com/xpress/category/perawatan-diri', '1.0.0', repeat('b', 64), '{"productId": 102}'::jsonb, NOW()),
('ci_klik_3', 'Klik Indomaret', 'Home Care', 'Super Pell Pembersih Lantai Fresh Apple 770mL', 14900.00, 16900.00, '12%', 'Pembersih lantai wangi apel', 'https://www.klikindomaret.com/xpress/super-pell-770ml', 'https://www.klikindomaret.com/xpress/category/kebutuhan-rumah', '1.0.0', repeat('c', 64), '{"productId": 103}'::jsonb, NOW())
ON CONFLICT (record_id) DO NOTHING;

INSERT INTO raw.tokopedia_products VALUES
('ci_toko_1', 'Tokopedia', 'Food', 'Bango Kecap Manis Pouch 520ml', 22900.00, 26500.00, '14%', 'Unilever Official - Jakarta', 'https://www.tokopedia.com/unilever/bango-520ml', 'https://www.tokopedia.com/search?q=kecap+bango&st=product', '1.0.0', repeat('d', 64), '{"id": 201}'::jsonb, NOW()),
('ci_toko_2', 'Tokopedia', 'Body Care', 'Pepsodent Pasta Gigi White 225g', 17900.00, 21000.00, '15%', 'Unilever Official - Jakarta', 'https://www.tokopedia.com/unilever/pepsodent-225g', 'https://www.tokopedia.com/search?q=pepsodent&st=product', '1.0.0', repeat('e', 64), '{"id": 202}'::jsonb, NOW()),
('ci_toko_3', 'Tokopedia', 'Home Care', 'Super Pell Pembersih Lantai Fresh Apple 770ml', 13500.00, 16900.00, '20%', 'Unilever Official - Jakarta', 'https://www.tokopedia.com/unilever/super-pell-770ml', 'https://www.tokopedia.com/search?q=super+pell&st=product', '1.0.0', repeat('f', 64), '{"id": 203}'::jsonb, NOW())
ON CONFLICT (record_id) DO NOTHING;
