.PHONY: help up down restart crawl crawl-klik crawl-tokped dbt dbt-freshness dbt-test recommend api superset airflow logs clean

help:
	@echo "Available commands:"
	@echo "  make up            - Start full stack (Postgres, Redis, Crawler, dbt, API, Superset, Airflow)"
	@echo "  make down          - Stop all containers"
	@echo "  make restart       - Rebuild and restart all containers"
	@echo "  make crawl         - Run both crawlers (Klik Indomaret Food + Tokopedia)"
	@echo "  make crawl-klik    - Run Klik Indomaret crawler only"
	@echo "  make crawl-tokped  - Run Tokopedia crawler only"
	@echo "  make dbt           - Run dbt seed, models, snapshot, and tests"
	@echo "  make dbt-freshness - Run dbt source freshness check"
	@echo "  make dbt-test      - Run dbt data quality tests"
	@echo "  make recommend     - Re-run batch pricing recommendation model (gold.fct_price_recommendation)"
	@echo "  make api           - Start FastAPI service only"
	@echo "  make superset      - Start Apache Superset dashboard only"
	@echo "  make airflow       - Start Apache Airflow orchestrator only"
	@echo "  make logs          - Follow container logs"
	@echo "  make clean         - Stop containers and remove volumes"

up:
	docker compose up --build -d

down:
	docker compose down

restart:
	docker compose down && docker compose up --build -d

crawl:
	docker compose run --rm crawler

crawl-klik:
	docker compose run --rm crawler sh -c "python src/main.py --source klikindomaret --category Food --headless && sleep 5 && python src/main.py --source klikindomaret --category 'Body Care' --headless && sleep 5 && python src/main.py --source klikindomaret --category 'Home Care' --headless"

crawl-tokped:
	docker compose run --rm crawler python src/main.py --source tokopedia --headless

dbt:
	docker compose run --rm dbt

dbt-freshness:
	docker compose run --rm dbt dbt source freshness --profiles-dir .

dbt-test:
	docker compose run --rm dbt dbt test --profiles-dir .

recommend:
	docker compose run --rm dbt dbt run --select fct_price_recommendation --profiles-dir .

api:
	docker compose up -d postgres backend_api

superset:
	docker compose up -d postgres redis superset-init superset

superset-provision:
	python dashboard/superset/provision_superset.py

airflow:
	docker compose up -d postgres airflow-init airflow-webserver airflow-scheduler

logs:
	docker compose logs -f

clean:
	docker compose down -v --remove-orphans
