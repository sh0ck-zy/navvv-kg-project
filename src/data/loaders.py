"""
Data loading module for ML Research Knowledge Graph.
Handles loading paper data from different sources.
"""

import json
import os
import pandas as pd
from typing import List, Dict, Any, Optional
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_semantic_data(data_path: str, max_papers: Optional[int] = None) -> List[Dict[str, Any]]:
    """
    Load data from Semantic Scholar JSON file.
    
    Args:
        data_path: Path to the JSON file
        max_papers: Maximum number of papers to load (takes top N by citation count if provided)
        
    Returns:
        List of paper dictionaries
    """
    if not os.path.exists(data_path):
        logger.error(f"File not found: {data_path}")
        return []
    
    logger.info(f"Loading Semantic Scholar data from {data_path}")
    try:
        with open(data_path, "r", encoding="utf-8") as f:
            all_papers = json.load(f)
        
        # Sort by citation count if available
        if all_papers and "citationCount" in all_papers[0]:
            all_papers.sort(key=lambda x: x.get("citationCount", 0), reverse=True)
            
        # Limit to max_papers if specified
        if max_papers is not None and max_papers > 0 and len(all_papers) > max_papers:
            logger.info(f"Limiting to top {max_papers} papers by citation count")
            all_papers = all_papers[:max_papers]
            
        logger.info(f"Loaded {len(all_papers)} papers from Semantic Scholar")
        return all_papers
    except Exception as e:
        logger.error(f"Error loading Semantic Scholar data: {e}")
        return []


def load_arxiv_data(data_path: str, max_papers: Optional[int] = None) -> List[Dict[str, Any]]:
    """
    Load data from ArXiv JSON file (one JSON object per line).
    
    Args:
        data_path: Path to the JSON file
        max_papers: Maximum number of papers to load (random sample if provided)
        
    Returns:
        List of paper dictionaries
    """
    if not os.path.exists(data_path):
        logger.error(f"File not found: {data_path}")
        return []
    
    logger.info(f"Loading ArXiv data from {data_path}")
    arxiv_data = []
    try:
        with open(data_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    paper = json.loads(line)
                    arxiv_data.append(paper)
                except json.JSONDecodeError as e:
                    logger.warning(f"Skipping invalid JSON: {e}")
                    continue
        
        # Sample if max_papers is specified
        if max_papers is not None and max_papers > 0 and len(arxiv_data) > max_papers:
            logger.info(f"Sampling {max_papers} papers from {len(arxiv_data)} total ArXiv papers")
            arxiv_data = list(pd.DataFrame(arxiv_data).sample(n=max_papers, random_state=42).to_dict(orient="records"))
        
        logger.info(f"Loaded {len(arxiv_data)} papers from ArXiv")
        return arxiv_data
    except Exception as e:
        logger.error(f"Error loading ArXiv data: {e}")
        return []


def load_paper_data(config: Dict[str, Any]) -> pd.DataFrame:
    """
    Main function to load and combine paper data from all sources.
    
    Args:
        config: Configuration dictionary
        
    Returns:
        DataFrame with combined paper data
    """
    from .processors import normalize_paper_data, reconcile_papers
    
    # Load Semantic Scholar data
    ss_config = config["data"]["semantic_scholar"]
    ss_papers = load_semantic_data(ss_config["path"], ss_config["max_papers"])
    normalized_ss = normalize_paper_data(ss_papers, "semanticscholar")
    
    # Load ArXiv data
    arxiv_config = config["data"]["arxiv"]
    arxiv_papers = load_arxiv_data(arxiv_config["path"], arxiv_config["max_papers"])
    normalized_arxiv = normalize_paper_data(arxiv_papers, "arxiv")
    
    # Combine and create DataFrame
    all_papers = normalized_ss + normalized_arxiv
    papers_df = pd.DataFrame(all_papers)
    
    # Reconcile papers to remove duplicates
    logger.info(f"Total combined papers before reconciliation: {len(papers_df)}")
    reconciled_df = reconcile_papers(papers_df)
    logger.info(f"Total papers after reconciliation: {len(reconciled_df)}")
    
    return reconciled_df