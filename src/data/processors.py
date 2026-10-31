"""
Data processing module for ML Research Knowledge Graph.
Handles data normalization, reconciliation and preprocessing.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any
import logging
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from tqdm import tqdm

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def normalize_paper_data(papers: List[Dict[str, Any]], source: str) -> List[Dict[str, Any]]:
    """
    Normalize paper data to a common schema across different sources.
    
    Args:
        papers: List of paper dictionaries
        source: Source identifier (e.g., 'semanticscholar', 'arxiv')
        
    Returns:
        List of normalized paper dictionaries
    """
    normalized = []
    
    for paper in papers:
        if source == "semanticscholar":
            norm_paper = {
                "paper_id": paper.get("paperId", ""),
                "title": paper.get("title", ""),
                "abstract": paper.get("abstract", ""),
                "year": paper.get("year"),
                "venue": paper.get("venue", ""),
                "authors": [author.get("name", "") for author in paper.get("authors", [])],
                "citation_count": paper.get("citationCount"),
                "reference_count": paper.get("referenceCount"),
                "source": "semanticscholar",
                "raw_data": paper
            }
        elif source == "arxiv":
            # Convert Unix timestamp to year if available
            year = None
            if paper.get("update_date"):
                try:
                    year = int(paper.get("update_date") / 1000 / 60 / 60 / 24 / 365 + 1970)
                except (ValueError, TypeError):
                    pass
            
            norm_paper = {
                "paper_id": paper.get("id", ""),
                "title": paper.get("title", ""),
                "abstract": paper.get("abstract", ""),
                "year": year,
                "venue": paper.get("venue", ""),
                "authors": paper.get("authors", "").split(",") if paper.get("authors") else [],
                "citation_count": None,
                "reference_count": None,
                "categories": paper.get("categories", "").split() if paper.get("categories") else [],
                "source": "arxiv",
                "raw_data": paper
            }
        else:
            logger.warning(f"Unknown source: {source}, skipping paper")
            continue
        
        # Filter out papers with missing critical fields
        if not norm_paper["paper_id"] or not norm_paper["title"]:
            continue
            
        normalized.append(norm_paper)
    
    logger.info(f"Normalized {len(normalized)} papers from {source}")
    return normalized


def reconcile_papers(papers_df: pd.DataFrame) -> pd.DataFrame:
    """
    Reconcile papers from different sources to avoid duplicates.
    Uses title similarity for matching.
    
    Args:
        papers_df: DataFrame with normalized papers
        
    Returns:
        DataFrame with duplicates removed
    """
    # Check if we have multiple sources
    sources = papers_df["source"].unique()
    if len(sources) <= 1:
        logger.info("Only one source, no reconciliation needed")
        return papers_df
    
    logger.info(f"Reconciling papers from sources: {', '.join(sources)}")
    
    # Get papers from each source
    papers_by_source = {source: papers_df[papers_df["source"] == source] for source in sources}
    
    # Use TF-IDF to compute title similarity
    vectorizer = TfidfVectorizer(stop_words='english')
    all_titles = papers_df["title"].tolist()
    title_vectors = vectorizer.fit_transform(all_titles)
    
    # Find potential duplicates
    duplicates = []
    for i, source1 in enumerate(sources[:-1]):
        for source2 in sources[i+1:]:
            df1 = papers_by_source[source1]
            df2 = papers_by_source[source2]
            
            logger.info(f"Checking for duplicates between {source1} and {source2}...")
            
            # Compute similarity for each pair
            for idx1, row1 in tqdm(df1.iterrows(), total=len(df1), desc=f"{source1}-{source2}"):
                title1 = row1["title"]
                vec1 = vectorizer.transform([title1])
                
                # Compute similarity with all titles from source2
                titles2 = df2["title"].tolist()
                vecs2 = vectorizer.transform(titles2)
                similarities = cosine_similarity(vec1, vecs2).flatten()
                
                # Find potential matches
                matches = [(idx2, sim) for idx2, sim in 
                           zip(df2.index, similarities) if sim > 0.9]
                
                for idx2, sim in matches:
                    duplicates.append((idx1, idx2, sim))
    
    # Keep the first occurrence of each paper
    to_drop = set()
    for idx1, idx2, sim in duplicates:
        # Prefer Semantic Scholar due to more metadata
        if papers_df.loc[idx1, "source"] == "semanticscholar":
            to_drop.add(idx2)
        else:
            to_drop.add(idx1)
    
    logger.info(f"Found {len(duplicates)} potential duplicates, removing {len(to_drop)} papers")
    
    # Create reconciled dataframe
    reconciled_df = papers_df.drop(list(to_drop))
    
    return reconciled_df


def preprocess_abstracts(papers_df: pd.DataFrame) -> pd.DataFrame:
    """
    Preprocess abstracts for analysis:
    - Remove papers with missing abstracts
    - Clean and normalize text
    - Add abstract length as a feature
    
    Args:
        papers_df: DataFrame with papers
        
    Returns:
        DataFrame with preprocessed abstracts
    """
    # Copy to avoid modifying original
    df = papers_df.copy()
    
    # Count papers before filtering
    total_before = len(df)
    
    # Remove papers with missing abstracts
    df = df[df["abstract"].notna() & (df["abstract"] != "")]
    total_after = len(df)
    logger.info(f"Removed {total_before - total_after} papers with missing abstracts")
    
    # Clean abstracts
    df["abstract_clean"] = df["abstract"].astype(str).apply(lambda x: x.strip())
    
    # Add abstract length in words as a feature
    df["abstract_length"] = df["abstract_clean"].apply(lambda x: len(x.split()))
    
    # Remove extremely short abstracts (less than 10 words)
    count_before = len(df)
    df = df[df["abstract_length"] >= 10]
    logger.info(f"Removed {count_before - len(df)} papers with very short abstracts")
    
    return df