import hashlib
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

import psycopg2
from psycopg2 import sql
from psycopg2.extras import Json, execute_values

from observability import IngestionLoadError, get_json_logger, log_event

logger = get_json_logger("bfi.crawler.raw_loader")
CRAWLER_VERSION = "1.0.0"
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

SOURCE_TABLES = {
    "klikindomaret": "klikindomaret_products",
    "tokopedia": "tokopedia_products",
    "blibli": "blibli_products",
}


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def make_record_id(platform: str, product_key: str, crawled_at_iso: str) -> str:
    date_part = crawled_at_iso[:10]
    raw = f"{platform.lower()}|{product_key}|{date_part}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def make_payload_hash(raw_payload: dict) -> str:
    canonical = json.dumps(raw_payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _load_dotenv() -> None:
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def _ensure_table(cur, table_name: str) -> None:
    idx_name = f"idx_{table_name}_crawled_at"
    cur.execute("CREATE SCHEMA IF NOT EXISTS raw;")
    cur.execute(
        sql.SQL(
            """
            CREATE TABLE IF NOT EXISTS raw.{table} (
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
            """
        ).format(table=sql.Identifier(table_name))
    )
    cur.execute(
        sql.SQL(
            "CREATE INDEX IF NOT EXISTS {idx} ON raw.{table} (crawled_at);"
        ).format(idx=sql.Identifier(idx_name), table=sql.Identifier(table_name))
    )


def load_to_raw(source: str, rows: list[dict]) -> tuple[int, int]:
    if source not in SOURCE_TABLES:
        raise ValueError(f"Source tidak dikenal: {source}. Pilih: {list(SOURCE_TABLES)}")

    _load_dotenv()
    password = os.getenv("POSTGRES_PASSWORD")
    if not password:
        log_event(
            logger,
            logging.WARNING,
            "db_skip_missing_password",
            "POSTGRES_PASSWORD belum diset di .env lokal; skip penulisan ke PostgreSQL",
            source=source,
        )
        return (0, 0)

    table_name = SOURCE_TABLES[source]
    insert_query = sql.SQL(
        """
        INSERT INTO raw.{table} (
            record_id, platform, kategori, nama_produk, price, original_price,
            discount, detail_produk, url, source_url, crawler_version,
            payload_hash, raw_payload, crawled_at
        ) VALUES %s
        ON CONFLICT (record_id) DO NOTHING
        RETURNING record_id;
        """
    ).format(table=sql.Identifier(table_name))

    try:
        conn = psycopg2.connect(
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=int(os.getenv("POSTGRES_PORT", "5432")),
            dbname=os.getenv("POSTGRES_DB", "bfi_finance"),
            user=os.getenv("POSTGRES_USER", "dbt_user"),
            password=password,
        )
        try:
            with conn, conn.cursor() as cur:
                _ensure_table(cur, table_name)
                if not rows:
                    return (0, 0)
                values = [
                    (
                        r["record_id"],
                        r["platform"],
                        r["kategori"],
                        r["nama_produk"],
                        r["price"],
                        r["original_price"],
                        r["discount"],
                        r["detail_produk"],
                        r["url"],
                        r["source_url"],
                        r["crawler_version"],
                        r["payload_hash"],
                        Json(r["raw_payload"]),
                        r["crawled_at"],
                    )
                    for r in rows
                ]
                inserted = len(execute_values(cur, insert_query, values, fetch=True))
        finally:
            conn.close()
    except psycopg2.Error as exc:
        log_event(
            logger,
            logging.ERROR,
            "raw_load_failed",
            f"Gagal menulis ke raw.{table_name}",
            source=source,
            table=f"raw.{table_name}",
            error=str(exc),
        )
        raise IngestionLoadError(f"PostgreSQL error saat menulis raw.{table_name}: {exc}") from exc

    skipped = len(rows) - inserted
    log_event(
        logger,
        logging.INFO,
        "raw_load_completed",
        f"Selesai menulis ke raw.{table_name}",
        source=source,
        table=f"raw.{table_name}",
        inserted=inserted,
        skipped_duplicate=skipped,
    )
    return (inserted, skipped)
