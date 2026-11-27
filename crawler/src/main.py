import argparse
import logging
import sys
import time

from observability import (
    CrawlerError,
    get_json_logger,
    load_crawler_config,
    log_event,
    validate_batch,
)
from raw_loader import load_to_raw
from scrape_klikindomaret_api import CATEGORIES as KLIK_CATEGORIES
from scrape_klikindomaret_api import scrape_klikindomaret_api
from scrape_tokopedia_api import scrape_tokopedia

logger = get_json_logger("bfi.crawler.main")
EXIT_CODE_EMPTY_RESULT = 99


def run_source(source: str, category: str, headless: bool, min_success_rate: float) -> dict:
    t0 = time.perf_counter()
    log_event(
        logger,
        logging.INFO,
        "crawl_started",
        f"Starting ingestion run for {source}",
        source=source,
        category=category if source == "klikindomaret" else "all",
        headless=headless,
    )

    if source == "klikindomaret":
        rows = scrape_klikindomaret_api(category=category, headless=headless)
    elif source == "tokopedia":
        rows = scrape_tokopedia(headless=headless)
    else:
        raise ValueError(f"Source tidak dikenal: {source}")

    validation = validate_batch(
        source=source,
        rows=rows,
        min_parse_success_rate=min_success_rate,
        logger=logger,
    )
    valid_rows = validation["valid_rows"]

    inserted, skipped = load_to_raw(source, valid_rows)
    duration_ms = round((time.perf_counter() - t0) * 1000, 1)
    duration_s = duration_ms / 1000.0
    rate = round(len(valid_rows) / duration_s, 2) if duration_s > 0 else 0.0

    summary = {
        "source": source,
        "records_extracted": len(rows),
        "records_valid": len(valid_rows),
        "records_dropped": validation["dropped_records"],
        "parse_success_rate": validation["parse_success_rate"],
        "alert_triggered": validation["alert_triggered"],
        "inserted": inserted,
        "skipped": skipped,
        "duration_ms": duration_ms,
        "records_per_sec": rate,
    }
    log_event(logger, logging.INFO, "crawl_summary", f"Finished ingestion run for {source}", **summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingestion pipeline ke raw PostgreSQL")
    parser.add_argument(
        "--source",
        choices=["klikindomaret", "tokopedia", "all"],
        default="klikindomaret",
    )
    parser.add_argument(
        "--category",
        choices=list(KLIK_CATEGORIES),
        default="Food",
        help="Kategori Klik Indomaret (1 kategori per run)",
    )
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()

    try:
        config = load_crawler_config()
        min_success_rate = float(config.get("thresholds", {}).get("min_parse_success_rate", 0.90))
        sources = ["klikindomaret", "tokopedia"] if args.source == "all" else [args.source]
        failed_sources: list[str] = []
        empty_sources: list[str] = []
        for src in sources:
            summary = run_source(
                src, category=args.category, headless=args.headless, min_success_rate=min_success_rate
            )
            if summary["records_valid"] == 0:
                empty_sources.append(src)
            elif summary["alert_triggered"]:
                failed_sources.append(src)
        if failed_sources:
            log_event(
                logger,
                logging.ERROR,
                "crawl_failed",
                f"Ingestion failed quality threshold for: {', '.join(failed_sources)}",
                failed_sources=failed_sources,
                min_parse_success_rate=min_success_rate,
            )
            sys.exit(1)
        if empty_sources:
            log_event(
                logger,
                logging.WARNING,
                "empty_crawl_skip",
                f"No valid records extracted for {', '.join(empty_sources)}; exiting with skip code {EXIT_CODE_EMPTY_RESULT}",
                empty_sources=empty_sources,
                exit_code=EXIT_CODE_EMPTY_RESULT,
            )
            sys.exit(EXIT_CODE_EMPTY_RESULT)
    except CrawlerError as exc:
        log_event(logger, logging.ERROR, "crawler_error", str(exc), error_code=exc.code)
        sys.exit(1)
    except Exception as exc:
        logger.exception("Unhandled crawler failure", extra={"event": "unhandled_error", "extra_fields": {"error": str(exc)}})
        sys.exit(1)


if __name__ == "__main__":
    main()
