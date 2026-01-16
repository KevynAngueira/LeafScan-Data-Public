# Base image
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Copy Flask app
COPY storage_server.py .
COPY requirements.py .

# Install dependencies
RUN pip install --no-cache-dir -r /app/requirements.txt

# Expose port
EXPOSE 5000

# Run Flask server
CMD ["python", "storage_server.py"]
