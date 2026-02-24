# Base image
FROM python:3.11-slim

# Prevent Python buffering
ENV PYTHONUNBUFFERED=1

# Set working directory
WORKDIR /app

# Copy dependencies first (cache optimization)
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy project folder (preserve structure)
COPY LeafScanStorage ./LeafScanStorage

# Move into app directory
WORKDIR /app/LeafScanStorage

# Expose Flask port
EXPOSE 8000

# Run server
CMD ["python", "App.py"]