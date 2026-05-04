# Research Literature Expansion Service

API service that extracts citations from research papers and downloads referenced papers to expand your literature dataset.

## Architecture

**Modules:**
- `config.py` - Configuration management
- `citation_extractor.py` - Extract arXiv IDs and DOIs from PDFs
- `paper_downloader.py` - Download papers from arXiv and DOI sources
- `gcp_manager.py` - GCS storage operations
- `workflow_manager.py` - Orchestrate the expansion process
- `api_service.py` - FastAPI REST endpoints

## GCS Structure

**Source PDFs:** `gs://bucket_name/local_datasets/{model_id}/`  
**Expanded Dataset:** `gs://bucket_name/Expanded_dataset/{model_id}/`

## Local Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your bucket name

# Place service account credentials
cp path/to/credentials.json service_account_credentials.json

# Run locally
python api_service.py
```

## Docker Build

```bash
# Build image
docker build -t literature-expansion .

# Run container
docker run -p 8089:8089 \
  -v $(pwd)/service_account_credentials.json:/app/service_account_credentials.json \
  -e GCP_BUCKET_NAME=your-bucket-name \
  literature-expansion
```

## Deploy to Cloud Run

```bash
# Set variables
PROJECT_ID=your-project-id
REGION=us-central1
SERVICE_NAME=literature-expansion

# Build and push to Container Registry
gcloud builds submit --tag gcr.io/${PROJECT_ID}/${SERVICE_NAME}

# Deploy to Cloud Run
gcloud run deploy ${SERVICE_NAME} \
  --image gcr.io/${PROJECT_ID}/${SERVICE_NAME} \
  --platform managed \
  --region ${REGION} \
  --memory 2Gi \
  --timeout 3600 \
  --set-env-vars GCP_BUCKET_NAME=your-bucket-name \
  --service-account your-service-account@${PROJECT_ID}.iam.gserviceaccount.com \
  --allow-unauthenticated
```

## API Endpoints

### Start Expansion
```bash
POST /expand
{
  "model_id": "model_123",
  "bucket_name": "your-bucket-name"
}

Response:
{
  "task_id": "uuid",
  "model_id": "model_123",
  "status": "started",
  "message": "Literature expansion started"
}
```

### Check Task Status
```bash
GET /tasks/{task_id}

Response:
{
  "status": "completed",
  "model_id": "model_123",
  "results": {
    "source_pdfs": 10,
    "citations_found": 150,
    "papers_downloaded": 140,
    "papers_uploaded": 140,
    "duration_seconds": 320.5
  }
}
```

### Get Model Status
```bash
GET /status/{model_id}?bucket_name=your-bucket

Response:
{
  "model_id": "model_123",
  "source_pdfs_count": 10,
  "expanded_pdfs_count": 140,
  "source_location": "gs://...",
  "target_location": "gs://..."
}
```

### Health Check
```bash
GET /health
```

## Usage Example

```python
import requests

API_URL = "https://your-service.run.app"

# Start expansion
response = requests.post(f"{API_URL}/expand", json={
    "model_id": "model_123",
    "bucket_name": "your-bucket-name"
})
task_id = response.json()["task_id"]

# Check progress
status = requests.get(f"{API_URL}/tasks/{task_id}")
print(status.json())
```

## Citation Extraction

**Supported formats:**
- arXiv: `arXiv:1234.5678`, `abs/1234.5678`
- DOI: `10.xxxx/xxxxx`

**Download sources:**
- arXiv papers: Direct from arxiv.org
- DOI papers: Via PMC and Unpaywall (open access)
- **GPT-5 Fallback**: Generates synthetic papers when downloads fail

## GPT-5 Fallback Feature

When papers cannot be downloaded (paywalled), the system automatically generates synthetic academic papers using GPT-5.

**How it works:**
1. Attempts to download from open access sources
2. If download fails, uses GPT-5 to generate realistic paper content
3. Creates PDF with proper academic structure
4. Saves as `generated_<doi>.pdf`

**Configuration:**
```bash
# In .env file
OPENAI_API_KEY=sk-your-api-key
MODEL_ID_GPT5=gpt-4  # or gpt-5-2025-08-07
ENABLE_FALLBACK_GENERATION=true
```

**Generated Papers Include:**
- Title and authors
- Abstract (200-300 words)
- Introduction, Methods, Results, Discussion
- Conclusion
- References

**Benefits:**
- Creates training datasets from paywalled citations
- Maintains dataset size even with limited open access
- Scientifically plausible synthetic content

## Configuration

Edit `.env` or set environment variables:

- `GCP_BUCKET_NAME` - Your GCS bucket
- `GCP_CREDENTIALS_PATH` - Path to service account JSON
- `DOWNLOAD_DELAY` - Seconds between downloads (default: 2)
- `DOWNLOAD_TIMEOUT` - Request timeout (default: 30)
- `LOG_LEVEL` - Logging level (default: INFO)

## Service Account Permissions

Required GCS permissions:
- `storage.objects.get`
- `storage.objects.create`
- `storage.objects.list`

## Notes

- Downloads respect rate limits with retry logic
- Temporary files are cleaned up after processing
- Tasks run in background; check status via task_id
- Existing papers are skipped (no re-download)