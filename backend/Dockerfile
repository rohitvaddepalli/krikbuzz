FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

COPY app ./app
COPY migrations ./migrations
COPY alembic.ini ./alembic.ini

EXPOSE 8000

CMD ["sh", "-c", "if [ \"$AUTO_MIGRATE\" = \"true\" ]; then alembic upgrade head && python -m app.db.seed; fi && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
