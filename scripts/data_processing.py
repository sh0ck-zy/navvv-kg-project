# data_processing.py
import os
import json
import pandas as pd
from config import DEFAULT_CONFIG

def load_semantic_data(data_path="data/processed/papers_semanticscholar_clean.json", max_papers=250):
    """Load pre-cleaned Semantic Scholar data and select the top max_papers."""
    if not os.path.exists(data_path):
        print(f"❌ Cleaned Semantic Scholar data not found at {data_path}")
        return []
    print(f"📄 Loading cleaned Semantic Scholar data from {data_path}")
    with open(data_path, "r", encoding="utf-8") as f:
        all_papers = json.load(f)
    if len(all_papers) > max_papers:
        all_papers = all_papers[:max_papers]
    print(f"✅ Using {len(all_papers)} semantic papers from {data_path}")
    return all_papers

def load_arxiv_data(data_path="data/processed/arxiv_ml_subset_clean.json", max_papers=None):
    """Load cleaned ArXiv data from a file (JSON Lines format)."""
    if not os.path.exists(data_path):
        print(f"❌ File not found: {data_path}")
        return []
    print(f"📄 Loading ArXiv ML papers dataset from {data_path}")
    arxiv_data = []
    with open(data_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                paper = json.loads(line)
                arxiv_data.append(paper)
            except json.JSONDecodeError as e:
                print(f"❌ JSON decode error in line: {e}")
                continue
    print(f"✅ Loaded {len(arxiv_data)} papers from ArXiv dataset")
    if max_papers is not None and len(arxiv_data) > max_papers:
        arxiv_data = list(pd.DataFrame(arxiv_data).sample(n=max_papers, random_state=42).to_dict(orient="records"))
        print(f"✅ Downsampled ArXiv dataset to {len(arxiv_data)} papers")
    return arxiv_data

def normalize_paper_data(papers, source):
    """Normalize paper data to a common schema."""
    normalized = []
    for paper in papers:
        if source == "semanticscholar":
            norm = {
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
            norm = {
                "paper_id": paper.get("id", ""),
                "title": paper.get("title", ""),
                "abstract": paper.get("abstract", ""),
                "year": int(paper.get("update_date", 0) / 1000 / 60 / 60 / 24 / 365 + 1970) if paper.get("update_date") else None,
                "venue": paper.get("venue", ""),
                "authors": paper.get("authors", "").split(",") if paper.get("authors") else [],
                "citation_count": None,
                "reference_count": None,
                "categories": paper.get("categories", "").split(),
                "source": "arxiv",
                "raw_data": paper
            }
        normalized.append(norm)
    return normalized

def reconcile_papers(papers_df):
    """Remove duplicate papers based on title similarity."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    print("🔄 Reconciling papers from different sources...")
    sources = papers_df["source"].unique()
    if len(sources) <= 1:
        print("✅ Only one source, no reconciliation needed")
        return papers_df

    papers_by_source = {source: papers_df[papers_df["source"] == source] for source in sources}
    vectorizer = TfidfVectorizer()
    all_titles = papers_df["title"].tolist()
    vectorizer.fit(all_titles)
    duplicates = []
    for i, source1 in enumerate(sources[:-1]):
        for source2 in sources[i+1:]:
            df1 = papers_by_source[source1]
            df2 = papers_by_source[source2]
            print(f"🔍 Checking for duplicates between {source1} and {source2}...")
            for idx1, row1 in df1.iterrows():
                vec1 = vectorizer.transform([row1["title"]])
                titles2 = df2["title"].tolist()
                vecs2 = vectorizer.transform(titles2)
                sims = cosine_similarity(vec1, vecs2).flatten()
                matches = [(idx2, sim) for idx2, sim in zip(df2.index, sims) if sim > 0.9]
                for idx2, sim in matches:
                    duplicates.append((idx1, idx2, sim))
    to_drop = set()
    for idx1, idx2, sim in duplicates:
        if papers_df.loc[idx1, "source"] == "semanticscholar":
            to_drop.add(idx2)
        else:
            to_drop.add(idx1)
    print(f"✅ Found {len(duplicates)} potential duplicates, removing {len(to_drop)} papers")
    reconciled_df = papers_df.drop(list(to_drop))
    print(f"✅ After reconciliation: {len(reconciled_df)} papers")
    return reconciled_df

def analyze_dataset(papers_df):
    """Perform EDA on the combined dataset."""
    import matplotlib.pyplot as plt
    import seaborn as sns

    print("📊 Dataset Overview:")
    print(f"Total papers: {len(papers_df)}")
    print("\n📊 Data Sources:")
    print(papers_df["source"].value_counts())
    plt.figure(figsize=(8, 8))
    plt.pie(papers_df["source"].value_counts(), labels=papers_df["source"].value_counts().index, autopct='%1.1f%%', startangle=90)
    plt.title('Distribution of Papers by Source')
    plt.axis('equal')
    plt.show()
    print("\n📊 Missing Values:")
    print(papers_df.isnull().sum())
    return None