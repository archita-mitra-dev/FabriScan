# Maruti FabriScan - Industrial AOI Backend Container
# Target Environment: Ubuntu 22.04 LTS / Docker Engine 24+
# Specification: MSIL-FS-SRS-2026-V1.0 Section 3.4

FROM python:3.11-slim-bookworm

# Avoid buffering and bytecode write delays in production
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install system dependencies for cryptography, psycopg, and reportlab
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python requirements
COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install -r requirements.txt

# Copy application code and migrations
COPY . /app

# Ensure storage directories exist
RUN mkdir -p /app/reports /app/evidence

# Non-root user for security compliance
RUN useradd -m -u 1001 fabriscan && \
    chown -R fabriscan:fabriscan /app

USER fabriscan

EXPOSE 8000

# Production Uvicorn invocation
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
