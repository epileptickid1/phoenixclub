FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend ALEMBIC_CONFIG=/app/database/alembic.ini

COPY requirements/base.txt requirements/base.txt
RUN pip install --no-cache-dir -r requirements/base.txt

COPY backend/app backend/app
COPY database/alembic.ini database/alembic.ini
COPY database/migrations database/migrations
COPY database/scripts database/scripts

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/backend/app/static/uploads \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
