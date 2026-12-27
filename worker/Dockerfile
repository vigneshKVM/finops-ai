# Base: official slim Python 3.11 image matching local dev and the API service
FROM python:3.11-slim

# Prevent .pyc files and flush stdout/stderr immediately so worker logs appear live in CloudWatch
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Run as a non-root user (security best practice for ECS Fargate)
RUN useradd --create-home --shell /bin/bash appuser

# Install dependencies first for Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy worker code (excluding venv, .env, sample PDFs via .dockerignore)
COPY . .

RUN chown -R appuser:appuser /app
USER appuser

# -u guarantees unbuffered output in addition to PYTHONUNBUFFERED=1
CMD ["python", "-u", "main.py"]
