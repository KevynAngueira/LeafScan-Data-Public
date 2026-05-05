# Base image
FROM python:3.11-slim

# Prevent Python buffering
ENV PYTHONUNBUFFERED=1

# Set working directory
WORKDIR /app

# -----------------------------
# Environment Variables
# -----------------------------
ENV LEAFSCAN_ENV=prod

# -----------------------------
# System deps (git required!)
# -----------------------------
RUN apt-get update \
 && apt-get install -y --no-install-recommends git \
 && rm -rf /var/lib/apt/lists/*

# -----------------------------
# Clone data repo
# -----------------------------
RUN git clone --depth 1 --branch backup-current-work \
    https://github.com/KevynAngueira/LeafScan-Data.git \
    /app/LeafScanStorage

# -----------------------------
# Install dependencies
# -----------------------------
RUN pip install --no-cache-dir -r /app/LeafScanStorage/requirements.txt

# -----------------------------
# Move into app directory
# -----------------------------
WORKDIR /app/LeafScanStorage

# Expose Flask port
EXPOSE 8000

# -----------------------------
# Run server
# -----------------------------
CMD ["python", "App.py"]