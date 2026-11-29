FROM python:3.13-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATABASE_PATH=/data/ovoz.sqlite3
COPY backend/requirements.txt ./
RUN python -m pip install --no-cache-dir --require-hashes -r requirements.txt \
    && mkdir /data && chown 10001:10001 /data
COPY backend/main.py backend/records.py backend/record_models.py backend/records.sql backend/dialogue.py ./backend/
COPY backend/routing.py backend/follow_up.py backend/jobs.py backend/records_v2.sql backend/live_boundary.py ./backend/
COPY backend/eigi_provider.py ./backend/
COPY scripts/hi.json ./scripts/hi.json
WORKDIR /app/backend
USER 10001:10001
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
