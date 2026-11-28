FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY apps/backend/requirements.txt apps/backend/requirements.lock.txt ./
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home --uid 10001 app
COPY --chown=app:app apps/backend/app ./app
COPY --chown=app:app apps/bot ./bot
COPY --chown=app:app apps/backend/alembic.ini ./alembic.ini
COPY --chown=app:app apps/backend/migrations ./migrations
USER app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
