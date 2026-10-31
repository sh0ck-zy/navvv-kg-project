"""
LLM-based extraction module to extract structured information from paper abstracts.
"""

import os
import json
import time
import requests
import pandas as pd
from typing import List, Dict, Any, Optional
import logging
from tqdm import tqdm
import openai

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class LLMExtractor:
    """
    Extract structured information from paper abstracts using an LLM API.
    """
    def __init__(self, config: Dict[str, Any]):
            """
            Initialize the LLM extractor.

            Args:
                config: Configuration dictionary with LLM settings
            """
            self.config = config["extraction"]["llm"]
            self.cache_dir = os.path.join(config["cache"]["directory"], "llm_extractions")
            self.cache_enabled = config["cache"]["enabled"]

            # Create cache directory if it doesn't exist
            if self.cache_enabled:
                os.makedirs(self.cache_dir, exist_ok=True)

            # Retrieve API key from environment variable
            api_key = os.getenv("OPENAI_API_KEY")

            # If API key is missing, raise an explicit error
            if not api_key:
                raise ValueError("❌ OpenAI API key is missing. Ensure it is set as an environment variable (OPENAI_API_KEY).")

            # Log API key usage (for debugging, mask key for security)
            logger.info("Using OpenAI API key from environment")

            # Initialize OpenAI client
            try:
                self.client = openai.OpenAI(api_key=api_key)
                logger.info("✅ OpenAI client initialized successfully.")
            except Exception as e:
                logger.error(f"❌ Failed to initialize OpenAI client: {e}")
                raise
        
    def _get_cache_path(self, paper_id: str) -> str:
        """Get the cache file path for a paper."""
        return os.path.join(self.cache_dir, f"{paper_id}.json")
    
    def _check_cache(self, paper_id: str) -> Optional[Dict[str, Any]]:
        """Check if extraction results are in cache."""
        if not self.cache_enabled:
            return None
            
        cache_path = self._get_cache_path(paper_id)
        if os.path.exists(cache_path):
            try:
                with open(cache_path, 'r') as f:
                    return json.load(f)
            except json.JSONDecodeError:
                logger.warning(f"Invalid cache file for {paper_id}")
                return None
        return None
    
    def _save_to_cache(self, paper_id: str, result: Dict[str, Any]) -> None:
        """Save extraction results to cache."""
        if not self.cache_enabled:
            return
            
        cache_path = self._get_cache_path(paper_id)
        with open(cache_path, 'w') as f:
            json.dump(result, f)
    
    def extract_from_abstract(self, paper_id: str, title: str, abstract: str) -> Dict[str, Any]:
        """
        Extract structured information from a paper abstract.
        
        Args:
            paper_id: Unique identifier for the paper
            title: Paper title
            abstract: Paper abstract text
            
        Returns:
            Dictionary with extracted information
        """
        # Check cache first
        cached_result = self._check_cache(paper_id)
        if cached_result:
            return cached_result
        
        # Use the prompt template from config, now with title included
        prompt = self.config["prompt_template"].format(title=title, abstract=abstract)
        
        try:
            # Make API request
            response = self.client.chat.completions.create(
                model=self.config["model"],
                messages=[
                    {"role": "system", "content": "You are a research assistant analyzing machine learning papers."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            
            # Extract and parse response
            result_text = response.choices[0].message.content
            
            try:
                result = json.loads(result_text)
                # Add original paper info
                result["paper_id"] = paper_id
                result["title"] = title
                
                # Cache the result
                self._save_to_cache(paper_id, result)
                
                return result
            except json.JSONDecodeError:
                logger.error(f"Failed to parse LLM response as JSON for paper {paper_id}")
                return {
                    "paper_id": paper_id,
                    "title": title,
                    "error": "Failed to parse response",
                    "raw_response": result_text
                }
                
        except Exception as e:
            logger.error(f"Error in LLM extraction for paper {paper_id}: {str(e)}")
            return {
                "paper_id": paper_id,
                "title": title,
                "error": str(e)
            }
    
    def extract_batch(self, papers_df: pd.DataFrame, sample_size: Optional[int] = None) -> pd.DataFrame:
        """
        Extract information from a batch of papers.
        
        Args:
            papers_df: DataFrame with papers
            sample_size: Number of papers to process (random sample)
            
        Returns:
            DataFrame with extracted information
        """
        # Use configured sample size if not specified
        if sample_size is None:
            sample_size = self.config.get("sample_size")
        
        # If sample_size is specified, take a random sample
        if sample_size and sample_size < len(papers_df):
            logger.info(f"Sampling {sample_size} papers for LLM extraction")
            sample_df = papers_df.sample(n=sample_size, random_state=42)
        else:
            sample_df = papers_df
        
        logger.info(f"Processing {len(sample_df)} papers with LLM extraction")
        
        results = []
        batch_size = self.config.get("batch_size", 5)
        
        # Process in batches to manage API rate limits
        for i in tqdm(range(0, len(sample_df), batch_size), desc="LLM Extraction Batches"):
            batch = sample_df.iloc[i:i+batch_size]
            
            for _, paper in batch.iterrows():
                paper_id = paper["paper_id"]
                title = paper["title"]
                abstract = paper["abstract"]
                
                if not isinstance(abstract, str) or len(abstract) < 10:
                    logger.warning(f"Skipping paper {paper_id} due to invalid abstract")
                    continue
                
                # Extract information
                result = self.extract_from_abstract(paper_id, title, abstract)
                results.append(result)
            
            # Sleep between batches to avoid API rate limits
            if i + batch_size < len(sample_df):
                time.sleep(1)
        
        # Convert results to DataFrame
        results_df = pd.DataFrame(results)
        logger.info(f"Completed LLM extraction for {len(results_df)} papers")
        
        return results_df


def extract_for_knowledge_graph(papers_df: pd.DataFrame, config: Dict[str, Any]) -> pd.DataFrame:
    """
    Main function to extract information from papers for the knowledge graph.
    
    Args:
        papers_df: DataFrame with papers
        config: Configuration dictionary
        
    Returns:
        DataFrame with extracted information
    """
    # Check if LLM extraction is enabled
    if not config["extraction"]["llm"]["enabled"]:
        logger.info("LLM extraction is disabled, skipping")
        return pd.DataFrame()
    
    # Initialize extractor
    extractor = LLMExtractor(config)
    
    # Extract information
    results_df = extractor.extract_batch(papers_df)
    
    return results_df