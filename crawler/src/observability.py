"""Resilience, external config, Pydantic validation, and structured JSON logging."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, ValidationError, model_validator

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "crawler_config.yaml"


class CrawlerError(Exception):
    """Base typed exception for crawler pipeline."""

    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.code = code


class ConfigError(CrawlerError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="CONFIG_ERROR")


class IngestionLoadError(CrawlerError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="INGESTION_LOAD_ERROR")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": getattr(record, "event", "log"),
            "message": record.getMessage(),
        }
        extra = getattr(record, "extra_fields", None)
        if isinstance(extra, dict):
            payload.update(extra)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def get_json_logger(name: str = "bfi.crawler") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


def log_event(
    logger: logging.Logger,
    level: int,
    event: str,
    message: str,
    **fields: Any,
) -> None:
    logger.log(level, message, extra={"event": event, "extra_fields": fields})


def load_crawler_config(config_path: Path | None = None) -> dict[str, Any]:
    path = config_path or DEFAULT_CONFIG_PATH
    if not path.exists():
        raise ConfigError(f"Crawler config not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML in {path}: {exc}") from exc
    if not isinstance(data, dict) or "sources" not in data:
        raise ConfigError(f"Missing 'sources' section in {path}")
    return data


def extract_with_fallback(node: dict[str, Any], candidate_paths: list[str], default: Any = None) -> Any:
    """Resolve nested dot-separated keys in priority order (resilience to schema drift)."""
    for path in candidate_paths:
        curr: Any = node
        found = True
        for part in path.split("."):
            if isinstance(curr, dict) and part in curr and curr[part] not in (None, ""):
                curr = curr[part]
            else:
                found = False
                break
        if found:
            return curr
    return default


class RawProductRecord(BaseModel):
    record_id: str = Field(min_length=64, max_length=64)
    platform: str = Field(min_length=2)
    kategori: str = Field(min_length=2)
    nama_produk: str = Field(min_length=2)
    price: float = Field(gt=0, le=50_000_000)
    original_price: float = Field(gt=0, le=50_000_000)
    discount: str = Field(min_length=1)
    detail_produk: str | None = ""
    url: str | None = ""
    source_url: str = Field(min_length=5)
    crawler_version: str = Field(min_length=1)
    payload_hash: str = Field(min_length=64, max_length=64)
    raw_payload: dict[str, Any]
    crawled_at: str = Field(min_length=10)

    @model_validator(mode="after")
    def check_original_price_gte_price(self) -> "RawProductRecord":
        if self.original_price < self.price:
            raise ValueError("original_price must be >= price")
        return self


def validate_batch(
    source: str,
    rows: list[dict[str, Any]],
    min_parse_success_rate: float = 0.90,
    logger: logging.Logger | None = None,
) -> dict[str, Any]:
    """Validate extracted rows with Pydantic and trigger structured alert on low success rate."""
    log = logger or get_json_logger()
    valid_rows: list[dict[str, Any]] = []
    invalid_samples: list[dict[str, Any]] = []

    for idx, row in enumerate(rows):
        try:
            validated = RawProductRecord.model_validate(row)
            valid_rows.append(validated.model_dump())
        except ValidationError as exc:
            if len(invalid_samples) < 5:
                invalid_samples.append(
                    {
                        "index": idx,
                        "nama_produk": row.get("nama_produk"),
                        "errors": [e["msg"] for e in exc.errors()],
                    }
                )

    total = len(rows)
    valid_count = len(valid_rows)
    dropped_count = total - valid_count
    success_rate = round(valid_count / total, 4) if total > 0 else 0.0
    alert_triggered = total == 0 or success_rate < min_parse_success_rate

    if alert_triggered:
        log_event(
            log,
            logging.ERROR,
            "parse_success_rate_alert",
            f"Parse success rate below threshold for {source}",
            source=source,
            total_records=total,
            valid_records=valid_count,
            dropped_records=dropped_count,
            parse_success_rate=success_rate,
            threshold=min_parse_success_rate,
            invalid_samples=invalid_samples,
        )
    else:
        log_event(
            log,
            logging.INFO,
            "schema_validation_passed",
            f"Schema validation passed for {source}",
            source=source,
            total_records=total,
            valid_records=valid_count,
            dropped_records=dropped_count,
            parse_success_rate=success_rate,
        )

    return {
        "valid_rows": valid_rows,
        "total_records": total,
        "valid_records": valid_count,
        "dropped_records": dropped_count,
        "parse_success_rate": success_rate,
        "alert_triggered": alert_triggered,
        "invalid_samples": invalid_samples,
    }
