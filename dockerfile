FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Copy Python dependencies
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Kafka client (si pas dans requirements.txt)
RUN pip install --no-cache-dir kafka-python

# Copy all project files
COPY . .

# Set Django settings
ENV DJANGO_SETTINGS_MODULE=core.settings
ENV PYTHONUNBUFFERED=1

# Default command for orchestrator
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
