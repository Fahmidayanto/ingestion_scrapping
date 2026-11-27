FROM mcr.microsoft.com/playwright/python:v1.49.0-noble

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config ./config
COPY src ./src

ENV PYTHONUNBUFFERED=1

CMD ["python", "src/main.py", "--source", "tokopedia", "--headless"]
