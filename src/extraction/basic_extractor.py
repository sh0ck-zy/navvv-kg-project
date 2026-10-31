"""
Basic extractor module for pattern matching and NLP-based extraction of datasets
from research paper abstracts.
"""

import re
import pandas as pd
from tqdm import tqdm
import spacy
from collections import Counter
import matplotlib.pyplot as plt
import seaborn as sns

class BasicExtractor:
    """
    Class for extracting datasets and other information from paper abstracts
    using pattern matching and NLP techniques.
    """
    
    def __init__(self, config, nlp_model=None):
        """
        Initialize the extractor with configuration and NLP model.
        
        Args:
            config (dict): Configuration dictionary from config.yaml
            nlp_model: Spacy NLP model (if None, will be loaded)
        """
        self.config = config
        self.confidence_threshold = config['extraction']['confidence_threshold']
        self.known_datasets = config['extraction']['known_datasets']
        
        # Load NLP model if not provided
        if nlp_model is None:
            try:
                self.nlp = spacy.load("en_core_web_sm")
                print("✅ Loaded spaCy model")
            except Exception as e:
                print(f"❌ Error loading spaCy model: {e}")
                print("⚠️ Installing spaCy model...")
                import subprocess
                subprocess.run(["python", "-m", "spacy", "download", "en_core_web_sm"])
                self.nlp = spacy.load("en_core_web_sm")
        else:
            self.nlp = nlp_model
    
    def extract_datasets_simple(self, text):
        """
        Extract datasets using simple pattern matching.
        
        Args:
            text (str): The text to analyze (typically paper abstract)
            
        Returns:
            list: List of tuples (dataset_name, context, confidence_score)
        """
        if not text or not isinstance(text, str):
            return []
        
        found = []
        text_lower = text.lower()
        
        for ds in self.known_datasets:
            if ds.lower() in text_lower:
                # Simple context check
                context = re.search(r'[^.]*\b' + re.escape(ds.lower()) + r'\b[^.]*\.', text_lower)
                if context:
                    found.append((ds, context.group(0), 0.8))  # Dataset, context, confidence
        
        return found
    
    def extract_datasets_nlp(self, text):
        """
        Extract datasets using NLP techniques.
        
        Args:
            text (str): The text to analyze (typically paper abstract)
            
        Returns:
            list: List of tuples (dataset_name, context, confidence_score)
        """
        if not text or not isinstance(text, str):
            return []
        
        found = []
        try:
            doc = self.nlp(text)
            
            # Look for entities that might be datasets
            for ent in doc.ents:
                if ent.label_ in ["ORG", "PRODUCT", "WORK_OF_ART"]:
                    # Check against known datasets
                    matches = [ds for ds in self.known_datasets if ds.lower() == ent.text.lower()]
                    if matches:
                        found.append((matches[0], ent.sent.text, 0.9))  # Known dataset with NER match
                    elif any(term in ent.text.lower() for term in ["dataset", "corpus", "benchmark"]):
                        found.append((ent.text, ent.sent.text, 0.7))  # Likely dataset
            
            # Rule-based extraction for datasets mentioned with specific patterns
            dataset_patterns = [
                r'(?:use|using|used|trained on|evaluate on|tested on)\s+(?:the\s+)?([A-Z][A-Za-z0-9\-]+)(?:\s+dataset)?',
                r'(?:the\s+)?([A-Z][A-Za-z0-9\-]+)(?:\s+dataset|corpus|benchmark)'
            ]
            
            for pattern in dataset_patterns:
                matches = re.finditer(pattern, text)
                for match in matches:
                    candidate = match.group(1)
                    # Check if candidate is a known dataset or looks like one
                    if candidate in self.known_datasets:
                        context = text[max(0, match.start() - 50):min(len(text), match.end() + 50)]
                        found.append((candidate, context, 0.85))
        except Exception as e:
            print(f"Warning: Error in NLP extraction: {e}")
        
        return found
    
    def extract_datasets(self, papers_df):
        """
        Extract datasets from paper abstracts using multiple techniques.
        
        Args:
            papers_df (pandas.DataFrame): DataFrame containing paper information
            
        Returns:
            pandas.DataFrame: DataFrame with extracted dataset information
        """
        all_extractions = []
        
        for i, paper in tqdm(papers_df.iterrows(), total=len(papers_df), desc="Extracting datasets"):
            paper_id = paper["paper_id"]
            abstract = paper["abstract"]
            
            if not isinstance(abstract, str) or len(abstract) < 10:
                continue
            
            # Apply both extraction methods
            try:
                simple_matches = self.extract_datasets_simple(abstract)
                nlp_matches = self.extract_datasets_nlp(abstract)
                
                # Combine and deduplicate results
                all_matches = {}
                for ds, context, conf in simple_matches + nlp_matches:
                    if ds in all_matches:
                        # Keep the higher confidence match
                        if conf > all_matches[ds][1]:
                            all_matches[ds] = (context, conf)
                    else:
                        all_matches[ds] = (context, conf)
                
                # Filter by confidence threshold
                for ds, (context, conf) in all_matches.items():
                    if conf >= self.confidence_threshold:
                        all_extractions.append({
                            "paper_id": paper_id,
                            "title": paper.get("title", ""),
                            "dataset": ds,
                            "context": context,
                            "confidence": conf,
                            "source": paper.get("source", ""),
                            "year": paper.get("year")
                        })
            except Exception as e:
                print(f"Error processing paper {paper_id}: {e}")
        
        extractions_df = pd.DataFrame(all_extractions)
        print(f"✅ Extracted {len(extractions_df)} dataset mentions from {papers_df['paper_id'].nunique()} papers")
        
        return extractions_df
    
    def analyze_extractions(self, extractions_df, show_plots=True):
        """
        Analyze extraction results with visualizations.
        
        Args:
            extractions_df (pandas.DataFrame): DataFrame with extracted dataset information
            show_plots (bool): Whether to display plots or just return data
            
        Returns:
            dict: Dictionary with analysis results
        """
        analysis_results = {}
        
        if len(extractions_df) == 0:
            print("⚠️ No extractions to analyze")
            return analysis_results
        
        # Show top datasets
        top_datasets = extractions_df["dataset"].value_counts().head(10)
        analysis_results["top_datasets"] = top_datasets
        
        if show_plots:
            print("\n📊 Top Extracted Datasets:")
            print(top_datasets)
            
            plt.figure(figsize=(12, 6))
            top_datasets.plot(kind="bar")
            plt.title("Top 10 Datasets Mentioned in Papers")
            plt.xlabel("Dataset")
            plt.ylabel("Mention Count")
            plt.tight_layout()
            plt.show()
            
            # Show extraction confidence distribution
            plt.figure(figsize=(10, 6))
            sns.histplot(extractions_df["confidence"], bins=10)
            plt.title("Distribution of Extraction Confidence Scores")
            plt.xlabel("Confidence Score")
            plt.ylabel("Count")
            plt.tight_layout()
            plt.show()
        
        # Year-wise dataset distribution (if year data is available)
        if 'year' in extractions_df.columns:
            year_dataset = extractions_df.groupby(['year', 'dataset']).size().reset_index(name='count')
            popular_datasets = extractions_df['dataset'].value_counts().head(5).index.tolist()
            
            top_by_year = year_dataset[year_dataset['dataset'].isin(popular_datasets)]
            analysis_results["dataset_trends"] = top_by_year
            
            if show_plots and len(top_by_year) > 0:
                plt.figure(figsize=(12, 6))
                for dataset in popular_datasets:
                    dataset_data = top_by_year[top_by_year['dataset'] == dataset]
                    if not dataset_data.empty:
                        plt.plot(dataset_data['year'], dataset_data['count'], 
                                marker='o', label=dataset)
                
                plt.title("Trends of Top Datasets Over Time")
                plt.xlabel("Year")
                plt.ylabel("Number of Papers")
                plt.legend()
                plt.grid(True, alpha=0.3)
                plt.tight_layout()
                plt.show()
        
        return analysis_results
    
    def merge_with_llm_extractions(self, basic_extractions_df, llm_extractions_df):
        """
        Merge basic extractions with LLM-based extractions.
        
        Args:
            basic_extractions_df (pandas.DataFrame): Basic extraction results
            llm_extractions_df (pandas.DataFrame): LLM extraction results
            
        Returns:
            pandas.DataFrame: Merged extraction results
        """
        # Create a copy of basic extractions to avoid modifying the original
        merged_df = basic_extractions_df.copy()
        
        # Create a mapping of paper_id to LLM extractions
        llm_extractions_map = {}
        for _, row in llm_extractions_df.iterrows():
            paper_id = row['paper_id']
            if paper_id not in llm_extractions_map:
                llm_extractions_map[paper_id] = []
            
            # Add the datasets extracted by LLM
            for dataset in row.get('datasets', []):
                llm_extractions_map[paper_id].append({
                    'dataset': dataset,
                    'context': row.get('abstract', '')[:100] + '...',  # Truncate for context
                    'confidence': 0.85,  # Assign slightly higher confidence to LLM extractions
                    'source': row.get('source', ''),
                    'year': row.get('year'),
                    'extraction_method': 'llm'
                })
        
        # Add LLM extractions to merged_df
        llm_rows = []
        for paper_id, extractions in llm_extractions_map.items():
            for ext in extractions:
                # Check if this dataset is already in basic_extractions for this paper
                existing = ((merged_df['paper_id'] == paper_id) & 
                            (merged_df['dataset'] == ext['dataset']))
                
                if not existing.any():
                    # Get paper title
                    title = ""
                    paper_rows = llm_extractions_df[llm_extractions_df['paper_id'] == paper_id]
                    if len(paper_rows) > 0:
                        title = paper_rows.iloc[0].get('title', '')
                    
                    # Add new row for this extraction
                    llm_rows.append({
                        'paper_id': paper_id,
                        'title': title,
                        'dataset': ext['dataset'],
                        'context': ext['context'],
                        'confidence': ext['confidence'],
                        'source': ext['source'],
                        'year': ext['year'],
                        'extraction_method': 'llm'
                    })
        
        # Add extraction method to basic extractions
        merged_df['extraction_method'] = 'basic'
        
        # Append LLM rows
        if llm_rows:
            llm_df = pd.DataFrame(llm_rows)
            merged_df = pd.concat([merged_df, llm_df], ignore_index=True)
        
        print(f"✅ Merged extractions: {len(merged_df)} total rows")
        print(f"   - Basic extraction: {len(basic_extractions_df)} rows")
        print(f"   - LLM extraction (new): {len(llm_rows)} rows")
        
        return merged_df