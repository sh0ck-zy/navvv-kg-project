# src/evaluation/metrics.py
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from collections import Counter

def evaluate_kg(papers_df, extractions_df, graph, llm_df=None):
    """
    Comprehensive evaluation of the knowledge graph and extraction quality.
    
    Parameters:
        papers_df (DataFrame): DataFrame of papers
        extractions_df (DataFrame): DataFrame of dataset extractions
        graph (py2neo.Graph): Neo4j graph connection
        llm_df (DataFrame): DataFrame of LLM extraction results
        
    Returns:
        dict: Evaluation metrics and summary
    """
    print("📏 Evaluating Knowledge Graph Quality...")
    
    # 1. Coverage Metrics
    papers_with_datasets = extractions_df["paper_id"].nunique()
    total_papers = papers_df["paper_id"].nunique()
    coverage = (papers_with_datasets / total_papers) * 100 if total_papers > 0 else 0
    
    print(f"\n📊 Dataset Extraction Coverage:")
    print(f"Papers with extracted datasets: {papers_with_datasets} / {total_papers} ({coverage:.2f}%)")
    
    # 2. Confidence Distribution
    plt.figure(figsize=(10, 6))
    sns.histplot(extractions_df["confidence"], bins=20, kde=True)
    plt.axvline(x=0.8, color='red', linestyle='--', label='High Confidence Threshold (0.8)')
    plt.title("Distribution of Dataset Extraction Confidence Scores")
    plt.xlabel("Confidence Score")
    plt.ylabel("Count")
    plt.legend()
    plt.tight_layout()
    plt.show()
    
    # 3. Source Comparison
    if "source" in extractions_df.columns:
        extraction_by_source = extractions_df.groupby("source")["paper_id"].nunique()
        papers_by_source = papers_df.groupby("source")["paper_id"].nunique()
        
        source_coverage = pd.DataFrame({
            "papers_with_datasets": extraction_by_source,
            "total_papers": papers_by_source
        }).fillna(0)
        
        source_coverage["coverage_pct"] = (source_coverage["papers_with_datasets"] / 
                                         source_coverage["total_papers"] * 100)
        
        print("\n📊 Dataset Extraction by Source:")
        print(source_coverage)
        
        plt.figure(figsize=(10, 6))
        source_coverage["coverage_pct"].plot(kind="bar")
        plt.title("Dataset Extraction Coverage by Source")
        plt.xlabel("Source")
        plt.ylabel("Coverage (%)")
        plt.tight_layout()
        plt.show()
    
    # 4. LLM Extraction Quality Assessment (NEW)
    if llm_df is not None and not llm_df.empty:
        print("\n📊 LLM Extraction Assessment:")
        
        # 4.1 Extraction Count by Type
        type_counts = llm_df["type"].value_counts()
        print("Extraction counts by type:")
        print(type_counts)
        
        plt.figure(figsize=(10, 6))
        type_counts.plot(kind="bar")
        plt.title("LLM Extraction Count by Type")
        plt.xlabel("Type")
        plt.ylabel("Count")
        plt.tight_layout()
        plt.show()
        
        # 4.2 Average Extractions Per Paper
        extractions_per_paper = llm_df.groupby("paper_id")["type"].count()
        avg_extractions = extractions_per_paper.mean()
        print(f"Average extractions per paper: {avg_extractions:.2f}")
        
        plt.figure(figsize=(10, 6))
        sns.histplot(extractions_per_paper, bins=15)
        plt.axvline(x=avg_extractions, color='red', linestyle='--', 
                    label=f'Average ({avg_extractions:.2f})')
        plt.title("Distribution of Extraction Count per Paper")
        plt.xlabel("Number of Extractions")
        plt.ylabel("Paper Count")
        plt.legend()
        plt.tight_layout()
        plt.show()
        
        # 4.3 Compare Datasets from Pattern-based vs LLM-based Extraction
        if 'dataset' in llm_df['type'].values:
            llm_datasets = set(llm_df[llm_df['type'] == 'dataset']['value'].unique())
            pattern_datasets = set(extractions_df['dataset'].unique())
            
            common_datasets = llm_datasets.intersection(pattern_datasets)
            llm_only = llm_datasets - pattern_datasets
            pattern_only = pattern_datasets - llm_datasets
            
            # Create a Venn diagram-like metrics
            print("\n📊 Dataset Extraction Comparison:")
            print(f"Total unique datasets from pattern-based extraction: {len(pattern_datasets)}")
            print(f"Total unique datasets from LLM-based extraction: {len(llm_datasets)}")
            print(f"Datasets found by both methods: {len(common_datasets)}")
            print(f"Datasets found only by LLM: {len(llm_only)}")
            print(f"Datasets found only by pattern matching: {len(pattern_only)}")
            
            # Compute Jaccard similarity
            jaccard = len(common_datasets) / len(llm_datasets.union(pattern_datasets)) if len(llm_datasets.union(pattern_datasets)) > 0 else 0
            print(f"Jaccard similarity between extraction methods: {jaccard:.2f}")
            
            # Create overlap visualization
            plt.figure(figsize=(8, 6))
            from matplotlib_venn import venn2
            venn2(subsets=(len(pattern_only), len(llm_only), len(common_datasets)), 
                  set_labels=('Pattern-based', 'LLM-based'))
            plt.title('Dataset Extraction Method Comparison')
            plt.tight_layout()
            plt.show()
    
    # 5. Graph Structure Evaluation
    print("\n📊 Knowledge Graph Structure Evaluation:")
    
    # Node type distribution
    query_node_types = """
    MATCH (n)
    WITH labels(n)[0] AS label, count(n) AS node_count
    RETURN label, node_count
    ORDER BY node_count DESC
    """
    node_types = graph.run(query_node_types).data()
    node_type_df = pd.DataFrame(node_types)
    
    if not node_type_df.empty:
        print("\nNode distribution by type:")
        print(node_type_df)
        
        plt.figure(figsize=(10, 6))
        plt.bar(node_type_df['label'], node_type_df['node_count'])
        plt.title('Knowledge Graph: Node Count by Type')
        plt.xlabel('Node Type')
        plt.ylabel('Count')
        plt.xticks(rotation=45)
        plt.tight_layout()
        plt.show()
    
    # Relationship type distribution
    query_rel_types = """
    MATCH ()-[r]->()
    WITH type(r) AS rel_type, count(r) AS rel_count
    RETURN rel_type, rel_count
    ORDER BY rel_count DESC
    """
    rel_types = graph.run(query_rel_types).data()
    rel_type_df = pd.DataFrame(rel_types)
    
    if not rel_type_df.empty:
        print("\nRelationship distribution by type:")
        print(rel_type_df)
        
        plt.figure(figsize=(10, 6))
        plt.bar(rel_type_df['rel_type'], rel_type_df['rel_count'])
        plt.title('Knowledge Graph: Relationship Count by Type')
        plt.xlabel('Relationship Type')
        plt.ylabel('Count')
        plt.xticks(rotation=45)
        plt.tight_layout()
        plt.show()
    
    # 6. Connectivity Analysis
    print("\n📊 Knowledge Graph Connectivity Analysis:")

    query_avg_degree = """
    MATCH (n)
    RETURN 
        coalesce(avg(size([(n)--() | 1])), 0) AS avg_degree, 
        coalesce(min(size([(n)--() | 1])), 0) AS min_degree, 
        coalesce(max(size([(n)--() | 1])), 0) AS max_degree
    """
    avg_degree = graph.run(query_avg_degree).data()[0]
    print(f"Average node degree: {avg_degree['avg_degree']:.2f}")
    print(f"Minimum node degree: {avg_degree['min_degree']}")
    print(f"Maximum node degree: {avg_degree['max_degree']}")

    
    # Centrality analysis for datasets
    query_dataset_centrality = """
    MATCH (d:Dataset)<-[r:USES_DATASET]-(p:Paper)
    WITH d.name AS dataset, count(r) AS paper_count
    RETURN dataset, paper_count
    ORDER BY paper_count DESC
    LIMIT 10
    """
    dataset_centrality = graph.run(query_dataset_centrality).data()
    dataset_centrality_df = pd.DataFrame(dataset_centrality)
    
    if not dataset_centrality_df.empty:
        print("\nTop 10 Datasets by Usage (Centrality):")
        print(dataset_centrality_df)
        
        plt.figure(figsize=(12, 6))
        plt.bar(dataset_centrality_df['dataset'], dataset_centrality_df['paper_count'])
        plt.title('Top 10 Datasets by Paper Count')
        plt.xlabel('Dataset')
        plt.ylabel('Number of Papers')
        plt.xticks(rotation=45, ha='right')
        plt.tight_layout()
        plt.show()
    
    # 7. Manual Validation Sample Generation
    sample_size = min(5, len(extractions_df))
    validation_sample = extractions_df.sample(sample_size)
    
    print("\n📋 Manual Validation Sample:")
    for i, row in validation_sample.iterrows():
        print(f"Paper: {row['title']}")
        print(f"Extracted Dataset: {row['dataset']} (Confidence: {row['confidence']:.2f})")
        print(f"Context: \"{row['context']}\"")
        print("-" * 80)
    
    # 8. Generate Final Metrics Dictionary
    evaluation_summary = {
        "dataset_coverage": {
            "overall": coverage,
            "by_source": source_coverage["coverage_pct"].to_dict() if "source" in extractions_df.columns else {}
        },
        "graph_metrics": {
            "node_counts": {item["label"]: item["node_count"] for item in node_types},
            "relationship_counts": {item["rel_type"]: item["rel_count"] for item in rel_types},
            "avg_degree": avg_degree['avg_degree'],
            "max_degree": avg_degree['max_degree']
        },
        "extraction_quality": {
            "avg_confidence": extractions_df["confidence"].mean() if "confidence" in extractions_df.columns else None,
            "llm_metrics": {
                "avg_extractions_per_paper": avg_extractions if llm_df is not None and not llm_df.empty else None,
                "dataset_comparison": {
                    "jaccard_similarity": jaccard if llm_df is not None and 'dataset' in llm_df['type'].values else None,
                    "common_count": len(common_datasets) if llm_df is not None and 'dataset' in llm_df['type'].values else None,
                    "llm_only_count": len(llm_only) if llm_df is not None and 'dataset' in llm_df['type'].values else None,
                    "pattern_only_count": len(pattern_only) if llm_df is not None and 'dataset' in llm_df['type'].values else None
                } if llm_df is not None and 'dataset' in llm_df['type'].values else {}
            } if llm_df is not None and not llm_df.empty else {}
        }
    }
    
    return evaluation_summary