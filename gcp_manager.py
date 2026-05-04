import os
import tempfile
import logging
from pathlib import Path
from typing import List, Optional

from google.cloud import storage

from config import settings

logger = logging.getLogger(__name__)

class GCPManager:
    """Manage GCP storage operations for literature expansion."""
    
    def __init__(self, bucket_name: str, credentials_path: Optional[str] = None):
        """
        Initialize GCP manager.
        
        Args:
            bucket_name: GCS bucket name
            credentials_path: Path to service account credentials
        """
        if credentials_path and os.path.exists(credentials_path):
            os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = credentials_path
        
        self.bucket_name = bucket_name
        self.client = storage.Client()
        self.bucket = self.client.bucket(bucket_name)
        logger.info(f"Initialized GCP manager for bucket: {bucket_name}")
    
    def get_source_prefix(self, model_id: str) -> str:
        """Get source PDF prefix for model ID."""
        return settings.SOURCE_PDF_PREFIX.format(model_id=model_id)
    
    def get_target_prefix(self, model_id: str) -> str:
        """Get target PDF prefix for model ID."""
        return settings.TARGET_PDF_PREFIX.format(model_id=model_id)
    
    def list_source_pdfs(self, model_id: str) -> List[str]:
        """
        List source PDFs for a model ID.
        
        Args:
            model_id: Model identifier
            
        Returns:
            List of PDF blob names
        """
        prefix = self.get_source_prefix(model_id)
        logger.info(f"Listing PDFs in gs://{self.bucket_name}/{prefix}")
        
        try:
            blobs = self.bucket.list_blobs(prefix=prefix)
            pdf_blobs = [blob.name for blob in blobs if blob.name.endswith('.pdf')]
            logger.info(f"Found {len(pdf_blobs)} source PDFs")
            return pdf_blobs
            
        except Exception as e:
            logger.error(f"Error listing source PDFs: {e}")
            return []
    
    def download_source_pdfs(self, model_id: str) -> str:
        """
        Download source PDFs to temporary directory.
        
        Args:
            model_id: Model identifier
            
        Returns:
            Path to temporary directory with PDFs
        """
        temp_dir = tempfile.mkdtemp(prefix=f"source_pdfs_{model_id}_")
        
        pdf_blobs = self.list_source_pdfs(model_id)
        
        if not pdf_blobs:
            logger.warning("No source PDFs found")
            return temp_dir
        
        for blob_name in pdf_blobs:
            local_path = os.path.join(temp_dir, os.path.basename(blob_name))
            try:
                self.bucket.blob(blob_name).download_to_filename(local_path)
                logger.debug(f"Downloaded: {os.path.basename(blob_name)}")
            except Exception as e:
                logger.error(f"Error downloading {blob_name}: {e}")
        
        logger.info(f"Downloaded {len(pdf_blobs)} PDFs to {temp_dir}")
        return temp_dir
    
    def upload_expanded_pdfs(self, model_id: str, local_dir: str) -> int:
        """
        Upload expanded papers (PDF/TXT) to target location.
        
        Args:
            model_id: Model identifier
            local_dir: Local directory with files to upload
            
        Returns:
            Number of files uploaded
        """
        target_prefix = self.get_target_prefix(model_id)
        
        # Get all PDF and TXT files
        pdf_files = list(Path(local_dir).glob("*.pdf"))
        txt_files = list(Path(local_dir).glob("*.txt"))
        all_files = pdf_files + txt_files
        
        # Exclude cache and metadata files
        all_files = [f for f in all_files if not f.name.startswith('.') and f.name != 'failed_dois.txt']
        
        if not all_files:
            logger.warning("No files found to upload")
            return 0
        
        uploaded = 0
        for file_path in all_files:
            blob_name = f"{target_prefix}{file_path.name}"
            
            try:
                blob = self.bucket.blob(blob_name)
                
                if blob.exists():
                    logger.debug(f"Already exists: {blob_name}")
                    continue
                
                blob.upload_from_filename(str(file_path))
                logger.debug(f"Uploaded: {blob_name}")
                uploaded += 1
                
            except Exception as e:
                logger.error(f"Error uploading {file_path.name}: {e}")
        
        logger.info(f"Uploaded {uploaded} files to gs://{self.bucket_name}/{target_prefix}")
        return uploaded
    
    def check_model_exists(self, model_id: str) -> bool:
        """
        Check if model ID has source PDFs.
        
        Args:
            model_id: Model identifier
            
        Returns:
            True if source PDFs exist
        """
        pdfs = self.list_source_pdfs(model_id)
        return len(pdfs) > 0