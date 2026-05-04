import os
import time
import logging
from pathlib import Path
from typing import Set, Optional, Tuple, List
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import settings
from paper_generator import PaperGenerator

logger = logging.getLogger(__name__)

class PaperDownloader:
    """Download research papers from various sources."""
    
    def __init__(self, output_dir: str):
        """
        Initialize paper downloader.
        
        Args:
            output_dir: Directory to save downloaded papers
        """
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        
        # Setup session with retry logic
        self.session = requests.Session()
        retry_strategy = Retry(
            total=settings.MAX_RETRIES,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        # Initialize paper generator for fallback
        self.paper_generator = PaperGenerator(output_dir) if settings.ENABLE_FALLBACK_GENERATION else None
        
        self.downloaded_count = 0
        self.failed_count = 0
        self.generated_count = 0
    
    def download_arxiv_paper(self, arxiv_id: str) -> bool:
        """
        Download a paper from arXiv.
        
        Args:
            arxiv_id: arXiv paper ID
            
        Returns:
            Success status
        """
        file_name = f"arxiv_{arxiv_id}.pdf"
        file_path = os.path.join(self.output_dir, file_name)
        
        if os.path.exists(file_path):
            logger.info(f"Already exists: {file_name}")
            return True
        
        url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        logger.info(f"Downloading: {file_name}")
        
        try:
            response = self.session.get(url, stream=True, timeout=settings.DOWNLOAD_TIMEOUT)
            response.raise_for_status()
            
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            logger.info(f"Saved: {file_name}")
            self.downloaded_count += 1
            time.sleep(settings.DOWNLOAD_DELAY)
            return True
            
        except Exception as e:
            logger.error(f"Failed to download {arxiv_id}: {e}")
            self.failed_count += 1
            return False
    
    def download_doi_paper(self, doi: str) -> bool:
        """
        Attempt to download paper via DOI (limited success due to paywalls).
        
        Args:
            doi: DOI string
            
        Returns:
            Success status
        """
        # Sanitize DOI for filename
        safe_doi = doi.replace('/', '_').replace(':', '_')
        file_name = f"doi_{safe_doi}.pdf"
        file_path = os.path.join(self.output_dir, file_name)
        
        if os.path.exists(file_path):
            logger.info(f"Already exists: {file_name}")
            return True
        
        logger.debug(f"Attempting DOI: {doi}")
        
        # Try 1: PubMed Central (best for biomedical)
        try:
            pmc_url = f"https://www.ncbi.nlm.nih.gov/pmc/utils/idconv/v1.0/?ids={doi}&format=json"
            response = self.session.get(pmc_url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                records = data.get('records', [])
                if records and 'pmcid' in records[0]:
                    pmcid = records[0]['pmcid']
                    pdf_url = f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmcid}/pdf/"
                    pdf_response = self.session.get(pdf_url, timeout=settings.DOWNLOAD_TIMEOUT)
                    if pdf_response.status_code == 200 and pdf_response.headers.get('Content-Type', '').startswith('application/pdf'):
                        with open(file_path, 'wb') as f:
                            f.write(pdf_response.content)
                        logger.info(f"Downloaded via PMC: {file_name}")
                        self.downloaded_count += 1
                        time.sleep(settings.DOWNLOAD_DELAY)
                        return True
        except Exception as e:
            logger.debug(f"PMC failed for {doi}: {e}")
        
        # Try 2: Unpaywall API for open access
        try:
            unpaywall_url = f"https://api.unpaywall.org/v2/{doi}?email=research@example.com"
            response = self.session.get(unpaywall_url, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('is_oa') and data.get('best_oa_location'):
                    pdf_url = data['best_oa_location'].get('url_for_pdf')
                    if pdf_url:
                        pdf_response = self.session.get(pdf_url, timeout=settings.DOWNLOAD_TIMEOUT)
                        if pdf_response.status_code == 200:
                            with open(file_path, 'wb') as f:
                                f.write(pdf_response.content)
                            logger.info(f"Downloaded via Unpaywall: {file_name}")
                            self.downloaded_count += 1
                            time.sleep(settings.DOWNLOAD_DELAY)
                            return True
        except Exception as e:
            logger.debug(f"Unpaywall failed for {doi}: {e}")
        
        logger.debug(f"DOI unavailable (paywalled): {doi}")
        self.failed_count += 1
        return False
    
    def download_papers(self, arxiv_ids: Set[str], dois: Set[str]) -> Tuple[int, int, int]:
        """
        Download papers with parallel GPT-5 fallback.
        
        Args:
            arxiv_ids: Set of arXiv IDs
            dois: Set of DOIs
            
        Returns:
            Tuple of (downloaded_count, generated_count, failed_count)
        """
        self.downloaded_count = 0
        self.generated_count = 0
        self.failed_count = 0
        
        # Download arXiv papers (sequential - usually small count)
        logger.info(f"Downloading {len(arxiv_ids)} arXiv papers")
        for arxiv_id in sorted(arxiv_ids):
            self.download_arxiv_paper(arxiv_id)
        
        # Process DOIs with parallel fallback
        logger.info(f"Processing {len(dois)} DOIs (parallel download + generation)")
        
        failed_dois: List[str] = []
        downloaded_dois: Set[str] = set()
        
        # First: try downloads (parallel)
        with ThreadPoolExecutor(max_workers=settings.MAX_DOWNLOAD_WORKERS) as executor:
            future_to_doi = {
                executor.submit(self.download_doi_paper, doi): doi 
                for doi in dois
            }
            
            for future in as_completed(future_to_doi):
                doi = future_to_doi[future]
                try:
                    if future.result():
                        downloaded_dois.add(doi)
                except Exception as e:
                    logger.debug(f"Download exception {doi}: {e}")
        
        # Second: generate fallbacks for failed downloads (parallel)
        dois_to_generate = dois - downloaded_dois
        
        if dois_to_generate and self.paper_generator:
            logger.info(f"Generating {len(dois_to_generate)} papers via GPT-5 (parallel)")
            
            with ThreadPoolExecutor(max_workers=settings.MAX_GENERATION_WORKERS) as executor:
                future_to_doi = {
                    executor.submit(self.paper_generator.generate_paper, doi): doi 
                    for doi in dois_to_generate
                }
                
                for future in as_completed(future_to_doi):
                    doi = future_to_doi[future]
                    try:
                        if future.result():
                            self.generated_count += 1
                        else:
                            failed_dois.append(doi)
                    except Exception as e:
                        logger.error(f"Generation exception {doi}: {e}")
                        failed_dois.append(doi)
        else:
            failed_dois.extend(dois_to_generate)
        
        self.failed_count = len(failed_dois)
        
        # Save completely failed DOIs
        if failed_dois:
            doi_list_path = os.path.join(self.output_dir, "failed_dois.txt")
            with open(doi_list_path, 'w') as f:
                f.write('\n'.join(failed_dois))
            logger.info(f"Saved {len(failed_dois)} failed DOIs")
        
        logger.info(f"Complete: {self.downloaded_count} downloaded, {self.generated_count} generated, {self.failed_count} failed")
        return self.downloaded_count, self.generated_count, self.failed_count