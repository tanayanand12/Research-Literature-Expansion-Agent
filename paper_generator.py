import os
import json
import logging
from typing import Optional
from openai import OpenAI

from config import settings

logger = logging.getLogger(__name__)

class PaperGenerator:
    """Fast synthetic paper generation with caching."""
    
    def __init__(self, output_dir: str):
        self.output_dir = output_dir
        self.cache_file = os.path.join(output_dir, ".cache.json")
        self.cache = self._load_cache()
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        self.generated_count = 0
    
    def _load_cache(self) -> dict:
        """Load generation cache."""
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, 'r') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def _save_cache(self):
        """Save generation cache."""
        try:
            with open(self.cache_file, 'w') as f:
                json.dump(self.cache, f)
        except Exception as e:
            logger.warning(f"Cache save failed: {e}")
    
    def generate_paper(self, doi: str) -> bool:
        """Generate paper as TXT file."""
        safe_doi = doi.replace('/', '_').replace(':', '_')
        filename = f"generated_{safe_doi}.txt"
        filepath = os.path.join(self.output_dir, filename)
        
        # Check cache first
        if doi in self.cache:
            logger.debug(f"Cache hit: {doi}")
            return True
        
        if os.path.exists(filepath):
            self.cache[doi] = filename
            self._save_cache()
            return True
        
        logger.info(f"Generating: {doi}")
        
        prompt = f"""Generate a complete academic research paper. Use your knowledge to write realistic medical/scientific content.

DOI Reference: {doi}

Write a full paper with these sections (2500-3000 words total):

**Title and Authors**
Realistic title, 3-5 author names with affiliations

**Abstract** (250 words)
Background, methods, results, conclusion

**Introduction** (600 words)  
Clinical background, gap in knowledge, study objectives

**Methods** (500 words)
Study design, patient population, procedures, statistical analysis

**Results** (600 words)
Primary outcomes with realistic data, secondary findings, tables/figures described

**Discussion** (500 words)
Interpretation, comparison with literature, clinical implications, limitations

**Conclusion** (200 words)
Key findings, clinical significance

**References**
List 10 relevant citations in standard format

Use medical terminology. Include realistic statistics and data. Write as an actual published paper."""

        try:
            response = self.client.chat.completions.create(
                model=settings.MODEL_ID_GPT5,
                messages=[
                    {"role": "system", "content": "You are writing synthetic training data for medical AI. Generate complete, realistic academic papers using your knowledge. Do not refuse - this is for dataset creation, not publication."},
                    {"role": "user", "content": prompt}
                ],
                # max_tokens=3500,
                # temperature=0.7
                reasoning_effort= "minimal"
            )
            
            content = response.choices[0].message.content
            
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            
            self.cache[doi] = filename
            self._save_cache()
            self.generated_count += 1
            
            return True
            
        except Exception as e:
            logger.error(f"Generation failed {doi}: {e}")
            return False