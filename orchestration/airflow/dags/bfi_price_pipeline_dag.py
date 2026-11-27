"""Airflow DAG untuk orkestrasi pipeline analisis harga kompetitor BFI-FINANCE.

Alur eksekusi harian (@daily):
    crawl_klik_food -> crawl_klik_body_care -> crawl_klik_home_care --+
                                                                      +-> dbt_source_freshness
    crawl_tokopedia --------------------------------------------------+   -> dbt_build
                                                                          -> run_pricing_recommendation
                                                                          -> refresh_superset_dashboard

Penanganan sumber kosong (0 baris):
    Crawler keluar dengan exit code 99 -> task crawl bertanda SKIPPED (pink di UI).
    dbt_source_freshness tetap berjalan (NONE_FAILED_MIN_ONE_SUCCESS) selama minimal
    1 sumber crawl sukses dan tidak ada error teknis (exit code 1 / FAILED).
"""

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.utils.trigger_rule import TriggerRule

SKIP_EMPTY_EXIT_CODE = 99

DEFAULT_ARGS = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(minutes=20),
}

with DAG(
    dag_id="bfi_competitor_price_pipeline",
    default_args=DEFAULT_ARGS,
    description="End-to-end batch pipeline: crawl -> dbt build -> recommend -> refresh",
    schedule="0 6 * * *",
    start_date=datetime(2026, 11, 1),
    catchup=False,
    max_active_runs=1,
    tags=["bfi", "pricing", "dbt", "superset"],
) as dag:
    crawl_klik_food = BashOperator(
        task_id="crawl_klik_food",
        bash_command=(
            'PY="${CRAWLER_PYTHON:-python}" && '
            'cd /opt/bfi/crawler && "$PY" src/main.py --source klikindomaret --category Food --headless'
        ),
        skip_on_exit_code=SKIP_EMPTY_EXIT_CODE,
    )

    crawl_klik_body_care = BashOperator(
        task_id="crawl_klik_body_care",
        bash_command=(
            'PY="${CRAWLER_PYTHON:-python}" && '
            "sleep 5 && "
            'cd /opt/bfi/crawler && "$PY" src/main.py --source klikindomaret --category \'Body Care\' --headless'
        ),
        skip_on_exit_code=SKIP_EMPTY_EXIT_CODE,
        trigger_rule=TriggerRule.NONE_FAILED,
    )

    crawl_klik_home_care = BashOperator(
        task_id="crawl_klik_home_care",
        bash_command=(
            'PY="${CRAWLER_PYTHON:-python}" && '
            "sleep 5 && "
            'cd /opt/bfi/crawler && "$PY" src/main.py --source klikindomaret --category \'Home Care\' --headless'
        ),
        skip_on_exit_code=SKIP_EMPTY_EXIT_CODE,
        trigger_rule=TriggerRule.NONE_FAILED,
    )

    crawl_tokopedia = BashOperator(
        task_id="crawl_tokopedia",
        bash_command=(
            'PY="${CRAWLER_PYTHON:-python}" && '
            'cd /opt/bfi/crawler && "$PY" src/main.py --source tokopedia --headless'
        ),
        skip_on_exit_code=SKIP_EMPTY_EXIT_CODE,
    )

    dbt_source_freshness = BashOperator(
        task_id="dbt_source_freshness",
        bash_command=(
            'DBT="${DBT_BIN:-dbt}" && '
            'cd /opt/bfi/dbt_transforms && "$DBT" source freshness --profiles-dir .'
        ),
        trigger_rule=TriggerRule.NONE_FAILED_MIN_ONE_SUCCESS,
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=(
            'DBT="${DBT_BIN:-dbt}" && '
            'cd /opt/bfi/dbt_transforms && "$DBT" build --profiles-dir .'
        ),
    )

    run_pricing_recommendation = BashOperator(
        task_id="run_pricing_recommendation",
        bash_command=(
            'curl -sf -X POST "${API_BASE_URL:-http://backend_api:8000}/api/v1/recommendations/run" '
            '-H "X-API-Key: ${ADMIN_API_KEY:-dev-admin-key}" '
            '-H "Content-Type: application/json" '
            '-d \'{"model_version":"airflow_batch_v1.0"}\''
        ),
    )

    refresh_superset_dashboard = BashOperator(
        task_id="refresh_superset_dashboard",
        bash_command=(
            'curl -sf "${SUPERSET_BASE_URL:-http://superset:8088}/health" > /dev/null && '
            "echo 'Superset healthy; gold models refreshed.'"
        ),
    )

    crawl_klik_food >> crawl_klik_body_care >> crawl_klik_home_care
    (
        [crawl_klik_food, crawl_klik_body_care, crawl_klik_home_care, crawl_tokopedia]
        >> dbt_source_freshness
        >> dbt_build
        >> run_pricing_recommendation
        >> refresh_superset_dashboard
    )
