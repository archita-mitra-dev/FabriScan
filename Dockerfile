FROM node:22-alpine AS frontend-build

WORKDIR /src/Frontend
COPY Frontend/package*.json ./
RUN npm ci
COPY Frontend/ ./
ENV VITE_ENABLE_DEMO_ACCOUNTS=true
RUN npm run build

FROM python:3.11-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app/Backend
COPY Backend/requirements.txt ./requirements.txt
RUN pip install --upgrade pip && pip install -r requirements.txt
COPY Backend/ ./
COPY --from=frontend-build /src/Frontend/dist /app/Frontend/dist
COPY AI/models/ /app/AI/models/

RUN mkdir -p /var/data/reports /var/data/evidence \
    && useradd -m -u 1001 fabriscan \
    && chown -R fabriscan:fabriscan /app /var/data

USER fabriscan
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
