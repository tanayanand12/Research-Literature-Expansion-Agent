import os
import tempfile
import logging
from typing import Dict, Any
from datetime import datetime
from pathlib import Path

from citation_extractor import CitationExtractor
from paper_downloader import PaperDownloader
from gcp_manager import GCPManager
from config import settings

logger = logging.getLogger(__name__)

class WorkflowManager:
    """File-by-file literature expansion workflow."""
    
    def __init__(self, bucket_name: str, credentials_path: str = None):
        self.gcp_manager = GCPManager(bucket_name, credentials_path)
        self.citation_extractor = CitationExtractor()
    
    def process_single_file(self, pdf_path: str, model_id: str) -> Dict[str, int]:
        """
        Process one PDF file: extract citations, download, upload.
        
        Args:
            pdf_path: Path to source PDF
            model_id: Model identifier
            
        Returns:
            Metrics dictionary
        """
        pdf_name = Path(pdf_path).name
        logger.info(f"Processing: {pdf_name}")
        
        metrics = {
            "citations_found": 0,
            "downloaded": 0,
            "generated": 0,
            "uploaded": 0
        }
        
        # Extract citations from this file
        citations = self.citation_extractor.extract_citations_from_pdf(pdf_path)
        total_citations = len(citations["arxiv"]) + len(citations["doi"])
        metrics["citations_found"] = total_citations
        
        if total_citations == 0:
            logger.debug(f"No citations in {pdf_name}")
            return metrics
        
        logger.info(f"Found {total_citations} citations in {pdf_name}")
        
        # Create temp directory for downloads
        with tempfile.TemporaryDirectory(prefix=f"cit_{model_id}_") as temp_dir:
            # Download/generate papers
            downloader = PaperDownloader(temp_dir)
            downloaded, generated, failed = downloader.download_papers(
                citations["arxiv"],
                citations["doi"]
            )
            
            metrics["downloaded"] = downloaded
            metrics["generated"] = generated
            
            # Upload to GCS immediately
            if downloaded + generated > 0:
                uploaded = self.gcp_manager.upload_expanded_pdfs(model_id, temp_dir)
                metrics["uploaded"] = uploaded
                logger.info(f"Uploaded {uploaded} papers for {pdf_name}")
        
        return metrics
    
    def process_model(self, model_id: str) -> Dict[str, Any]:
        """
        Process all PDFs for a model file-by-file.
        
        Args:
            model_id: Model identifier
            
        Returns:
            Processing results
        """
        start_time = datetime.now()
        logger.info(f"Starting file-by-file processing for: {model_id}")
        
        results = {
            "model_id": model_id,
            "status": "failed",
            "source_pdfs": 0,
            "total_citations": 0,
            "papers_downloaded": 0,
            "papers_generated": 0,
            "papers_uploaded": 0,
            "error": None,
            "duration_seconds": 0
        }
        
        source_dir = None
        
        try:
            # Verify model exists
            if not self.gcp_manager.check_model_exists(model_id):
                raise ValueError(f"No source PDFs found for model: {model_id}")
            
            # Download all source PDFs once
            logger.info("Downloading source PDFs from GCS")
            source_dir = self.gcp_manager.download_source_pdfs(model_id)
            
            pdf_files = list(Path(source_dir).glob("*.pdf"))
            results["source_pdfs"] = len(pdf_files)
            
            if len(pdf_files) == 0:
                raise ValueError("No PDFs in source directory")
            
            logger.info(f"Processing {len(pdf_files)} PDFs file-by-file")
            
            # Process each file individually
            for i, pdf_file in enumerate(pdf_files, 1):
                logger.info(f"[{i}/{len(pdf_files)}] Processing {pdf_file.name}")
                
                try:
                    metrics = self.process_single_file(str(pdf_file), model_id)
                    results["total_citations"] += metrics["citations_found"]
                    results["papers_downloaded"] += metrics["downloaded"]
                    results["papers_generated"] += metrics["generated"]
                    results["papers_uploaded"] += metrics["uploaded"]
                    
                except Exception as e:
                    logger.error(f"Error processing {pdf_file.name}: {e}")
                    continue
            
            results["status"] = "completed"
            logger.info(f"Completed processing for {model_id}")
            
        except Exception as e:
            logger.error(f"Error processing model {model_id}: {e}", exc_info=True)
            results["error"] = str(e)
            results["status"] = "failed"
        
        finally:
            # Cleanup source directory
            if source_dir and os.path.exists(source_dir):
                try:
                    import shutil
                    shutil.rmtree(source_dir)
                    logger.debug(f"Cleaned up: {source_dir}")
                except Exception as e:
                    logger.warning(f"Failed to cleanup {source_dir}: {e}")
            
            end_time = datetime.now()
            results["duration_seconds"] = (end_time - start_time).total_seconds()
        
        return results
    
    def get_status(self, model_id: str) -> Dict[str, Any]:
        """Get status for a model."""
        try:
            source_pdfs = self.gcp_manager.list_source_pdfs(model_id)
            target_prefix = self.gcp_manager.get_target_prefix(model_id)
            
            target_blobs = self.gcp_manager.bucket.list_blobs(prefix=target_prefix)
            target_files = [b.name for b in target_blobs if b.name.endswith(('.pdf', '.txt'))]
            
            return {
                "model_id": model_id,
                "source_pdfs_count": len(source_pdfs),
                "expanded_files_count": len(target_files),
                "source_location": f"gs://{self.gcp_manager.bucket_name}/{self.gcp_manager.get_source_prefix(model_id)}",
                "target_location": f"gs://{self.gcp_manager.bucket_name}/{target_prefix}"
            }
            
        except Exception as e:
            logger.error(f"Error getting status for {model_id}: {e}")
            return {"model_id": model_id, "error": str(e)}