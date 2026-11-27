FROM apache/airflow:2.10.4-python3.11

ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

USER root

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    git \
    libatomic1 \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Isolated virtualenvs prevent dependency conflicts between Airflow, dbt, and Playwright
RUN python -m venv /opt/dbt-venv \
    && /opt/dbt-venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/dbt-venv/bin/pip install --no-cache-dir "dbt-postgres>=1.8.0" \
    && python -m venv /opt/crawler-venv \
    && /opt/crawler-venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/crawler-venv/bin/pip install --no-cache-dir \
        "playwright>=1.44.0" \
        "psycopg2-binary>=2.9.9" \
        "pydantic>=2.7.0" \
        "PyYAML>=6.0.1" \
    && /opt/crawler-venv/bin/playwright install --with-deps chromium \
    && chmod -R a+rx /ms-playwright /opt/dbt-venv /opt/crawler-venv

USER airflow
