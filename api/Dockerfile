# Stage/base: official slim Python 3.11 image (smaller + fewer attack-surface packages than full python:3.11)
FROM python:3.11-slim

# Prevent Python from writing .pyc files and enable unbuffered logs for CloudWatch/Docker
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Create a non-root user so the container never runs with root privileges in ECS
RUN useradd --create-home --shell /bin/bash appuser

# Copy requirements first so Docker caches the pip layer unless dependencies change
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy API source code
COPY src/ ./src/

RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# 0.0.0.0 binds to all interfaces so Docker / ALB can reach the container (localhost would be unreachable)
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
