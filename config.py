import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    """Application configuration settings."""
    
    # GCP Settings
    GCP_BUCKET_NAME: str = os.getenv("GCP_BUCKET_NAME", "")
    GCP_CREDENTIALS_PATH: str = os.getenv("GCP_CREDENTIALS_PATH", "service_account_credentials.json")
    
    # Path templates
    SOURCE_PDF_PREFIX: str = "localDatasets/{model_id}/"
    TARGET_PDF_PREFIX: str = "Expanded_dataset/{model_id}/"
    
    # Download settings
    DOWNLOAD_DELAY: int = 2
    DOWNLOAD_TIMEOUT: int = 30
    MAX_RETRIES: int = 3
    
    # API Settings
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8089
    
    # Logging
    LOG_LEVEL: str = "INFO"
    
    # OpenAI Settings
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    MODEL_ID_GPT5: str = os.getenv("MODEL_ID_GPT5", "gpt-5")
    ENABLE_FALLBACK_GENERATION: bool = True
    
    # Parallel Processing
    MAX_DOWNLOAD_WORKERS: int = 5
    MAX_GENERATION_WORKERS: int = 10
    
    class Config:
        env_file = ".env"
        case_sensitive = True

# Instantiate settings
settings = Settings()