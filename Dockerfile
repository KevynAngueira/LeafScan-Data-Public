# Base image
FROM python:3.11-slim

# Prevent Python buffering (important for Docker logs)
ENV PYTHONUNBUFFERED=1

# Set working directory
WORKDIR /app

# Copy dependency file first (better caching)
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY storage_server.py .

# Copy helper scripts directory
COPY LeafScanStorage ./LeafScanStorage

WORKDIR /app/LeafScanStorage

# Expose Flask port
EXPOSE 8000

# Run server
CMD ["python", "App.py"]
