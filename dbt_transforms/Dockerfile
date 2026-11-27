FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir dbt-postgres>=1.8.0

COPY . .

ENV PYTHONUNBUFFERED=1

CMD ["sh", "-c", "dbt source freshness --profiles-dir . || true && dbt build --profiles-dir ."]
