FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY config.py .
COPY citation_extractor.py .
COPY paper_downloader.py .
COPY gcp_manager.py .
COPY workflow_manager.py .
COPY api_service.py .

# Copy credentials if present (optional, wildcard makes it non-failing)
COPY service_account_credential*.json ./

# Expose port
EXPOSE 8089

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV API_PORT=8089

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:8089/health')"

# Run the application
CMD ["python", "api_service.py"]