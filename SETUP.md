# Setup Guide

This guide walks you through the initial setup required to run the Research Literature Expansion Agent.

## Prerequisites

- Python 3.9+
- Google Cloud Platform (GCP) account with Cloud Storage enabled
- OpenAI API key

## Installation Steps

### 1. Clone the Repository

```bash
git clone <repository-url>
cd research_literature_expansion_agent
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Google Cloud Platform (GCP)

#### a. Create a Service Account

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project or select an existing one
3. Navigate to **IAM & Admin** → **Service Accounts**
4. Click **Create Service Account**
5. Fill in the service account name and click **Create**
6. Grant the service account the **Storage Admin** role
7. Create a JSON key and download it

#### b. Set Up Credentials

1. Copy your downloaded service account JSON file to the project root
2. Rename it to `service_account_credentials.json`

Or reference it in the `.env` file:
```
GCP_CREDENTIALS_PATH=/path/to/your/credentials.json
```

### 4. Configure Environment Variables

1. Copy the example environment file:

```bash
cp .env.example .env
```

2. Edit `.env` and fill in your values:

```env
# GCP Configuration
GCP_BUCKET_NAME=your-actual-bucket-name
GCP_CREDENTIALS_PATH=service_account_credentials.json

# OpenAI Configuration
OPENAI_API_KEY=sk-proj-your-actual-openai-key

# Other configurations as needed...
```

### 5. Verify Setup

Run the application:

```bash
python -m uvicorn api_service:app --reload --host 0.0.0.0 --port 8089
```

The API should be available at `http://localhost:8089`

## Important Files

- `.env.example` - Template for environment variables (commit to repo)
- `.env` - Your actual configuration (DO NOT commit - added to .gitignore)
- `service_account_credentials.example.json` - Template for GCP credentials (commit to repo)
- `service_account_credentials.json` - Your actual GCP credentials (DO NOT commit - added to .gitignore)

## Development with Docker

Build the Docker image:

```bash
docker build -t research-literature-agent .
```

Run the container:

```bash
docker run -e GCP_BUCKET_NAME=your-bucket \
           -e OPENAI_API_KEY=your-key \
           -v /path/to/credentials.json:/app/service_account_credentials.json \
           -p 8089:8089 \
           research-literature-agent
```

## Security Notes

⚠️ **Never commit the following files:**
- `.env` (contains API keys)
- `service_account_credentials.json` (contains GCP credentials)

These files are listed in `.gitignore` to prevent accidental commits.

## Troubleshooting

### GCP Authentication Issues

- Verify `GCP_CREDENTIALS_PATH` points to a valid credentials file
- Ensure the service account has **Storage Admin** permissions
- Check that the bucket name matches exactly (case-sensitive)

### OpenAI API Issues

- Verify your API key is valid and not expired
- Check your OpenAI account has sufficient credits

### Port Already in Use

If port 8089 is already in use, update `API_PORT` in `.env`:
```env
API_PORT=8090
```

## Next Steps

See [README.md](README.md) for more information about the application and its features.
