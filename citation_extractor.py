import re
import logging
from typing import Set, Dict, List
from pathlib import Path

import fitz  # PyMuPDF

logger = logging.getLogger(__name__)

class CitationExtractor:
    """Extract citations from research papers."""
    
    # Patterns for different citation types
    ARXIV_PATTERN = r'(?:arXiv:|abs/)(\d{4}\.\d{4,5}(?:v\d+)?)'
    DOI_PATTERN = r'10\.\d{4,9}/[-._;()/:A-Za-z0-9]+'
    
    def __init__(self):
        """Initialize citation extractor."""
        self.arxiv_regex = re.compile(self.ARXIV_PATTERN, re.IGNORECASE)
        self.doi_regex = re.compile(self.DOI_PATTERN)
    
    def extract_text_from_pdf(self, pdf_path: str) -> str:
        """
        Extract all text from a PDF file.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Extracted text content
        """
        try:
            doc = fitz.open(pdf_path)
            text = "".join(page.get_text("text") for page in doc)
            doc.close()
            
            if not text.strip():
                logger.warning(f"No text extracted from {pdf_path}")
                return ""
            
            return text
            
        except Exception as e:
            logger.error(f"Error extracting text from {pdf_path}: {e}")
            return ""
    
    def extract_arxiv_ids(self, text: str) -> Set[str]:
        """
        Extract arXiv IDs from text.
        
        Args:
            text: Text to search
            
        Returns:
            Set of unique arXiv IDs
        """
        matches = self.arxiv_regex.findall(text)
        # Remove version suffix if present
        clean_ids = {match.split('v')[0] for match in matches}
        return clean_ids
    
    def extract_dois(self, text: str) -> Set[str]:
        """
        Extract DOIs from text.
        
        Args:
            text: Text to search
            
        Returns:
            Set of unique DOIs
        """
        matches = self.doi_regex.findall(text)
        # Clean up DOIs (remove trailing punctuation)
        clean_dois = {doi.rstrip('.,;:)]}') for doi in matches}
        return clean_dois
    
    def extract_citations_from_pdf(self, pdf_path: str) -> Dict[str, Set[str]]:
        """
        Extract all citations from a single PDF.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Dictionary with citation types and their IDs
        """
        logger.info(f"Processing: {Path(pdf_path).name}")
        
        text = self.extract_text_from_pdf(pdf_path)
        if not text:
            return {"arxiv": set(), "doi": set()}
        
        arxiv_ids = self.extract_arxiv_ids(text)
        dois = self.extract_dois(text)
        
        logger.info(f"Found {len(arxiv_ids)} arXiv IDs and {len(dois)} DOIs")
        
        return {
            "arxiv": arxiv_ids,
            "doi": dois
        }
    
    def extract_citations_from_directory(self, directory: str) -> Dict[str, Set[str]]:
        """
        Extract citations from all PDFs in a directory.
        
        Args:
            directory: Path to directory containing PDFs
            
        Returns:
            Aggregated citations from all PDFs
        """
        all_arxiv = set()
        all_dois = set()
        
        pdf_files = list(Path(directory).glob("*.pdf"))
        logger.info(f"Processing {len(pdf_files)} PDF files")
        
        for pdf_file in pdf_files:
            citations = self.extract_citations_from_pdf(str(pdf_file))
            all_arxiv.update(citations["arxiv"])
            all_dois.update(citations["doi"])
        
        logger.info(f"Total unique citations: {len(all_arxiv)} arXiv, {len(all_dois)} DOIs")
        
        return {
            "arxiv": all_arxiv,
            "doi": all_dois
        }