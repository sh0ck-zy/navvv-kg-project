# visualization/dashboard.py

import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np
from datetime import datetime
import os

def create_visualization_dashboard(data):
    """
    Create a comprehensive dashboard of visualizations from the KG analysis.
    
    Parameters:
        data (dict): Dictionary containing dataframes and analysis results
            - papers_df: DataFrame of all papers
            - extractions_df: DataFrame of dataset extractions
            - analysis_results: List of DataFrames from advanced queries
            - llm_extractions: DataFrame of LLM extractions (optional)
    
    Returns:
        str: Path to the saved dashboard file
    """
    print("📊 Creating Visualization Dashboard...")
    
    # Create results directory if it doesn't exist
    results_dir = "../results"
    os.makedirs(results_dir, exist_ok=True)
    
    # Create timestamp for unique filename
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    dashboard_file = f"{results_dir}/research_kg_dashboard_{timestamp}.png"
    
    # Extract data from the input dictionary
    papers_df = data["papers_df"]
    extractions_df = data["extractions_df"]
    analysis_results = data["analysis_results"]
    llm_extractions = data.get("llm_extractions")
    
    # Create a figure for the dashboard with appropriate size
    # Will increase height if we have LLM extractions
    has_llm = llm_extractions is not None and not llm_extractions.empty
    fig_height = 28 if has_llm else 24
    
    fig = plt.figure(figsize=(20, fig_height))
    
    # Configure the grid layout
    if has_llm:
        grid_rows = 5
    else:
        grid_rows = 4
        
    grid_cols = 2
    
    # 1. Papers by Year
    ax1 = fig.add_subplot(grid_rows, grid_cols, 1)
    year_counts = papers_df["year"].value_counts().sort_index()
    year_counts.plot(kind="bar", ax=ax1)
    ax1.set_title("Papers by Year", fontsize=14, fontweight='bold')
    ax1.set_xlabel("Year")
    ax1.set_ylabel("Number of Papers")
    ax1.tick_params(axis='x', rotation=45)
    ax1.grid(axis='y', linestyle='--', alpha=0.7)
    
    # 2. Papers by Source
    ax2 = fig.add_subplot(grid_rows, grid_cols, 2)
    source_counts = papers_df["source"].value_counts()
    source_counts.plot(kind="pie", ax=ax2, autopct='%1.1f%%', textprops={'fontsize': 12})
    ax2.set_title("Papers by Source", fontsize=14, fontweight='bold')
    ax2.set_ylabel("")
    
    # 3. Top Datasets (if available)
    if len(analysis_results) >= 1 and "dataset" in analysis_results[0].columns:
        df_top = analysis_results[0].head(15)
        ax3 = fig.add_subplot(grid_rows, grid_cols, 3)
        sns.barplot(y="dataset", x="usage_count", data=df_top, ax=ax3)
        ax3.set_title("Top Datasets by Usage Count", fontsize=14, fontweight='bold')
        ax3.set_xlabel("Number of Papers")
        ax3.set_ylabel("Dataset")
        ax3.grid(axis='x', linestyle='--', alpha=0.7)
    
    # 4. Dataset Trends Over Time (if available)
    if len(analysis_results) >= 2 and "year" in analysis_results[1].columns:
        df_trend = analysis_results[1]
        ax4 = fig.add_subplot(grid_rows, grid_cols, 4)
        
        # Select top datasets for readability
        top_datasets = extractions_df["dataset"].value_counts().head(8).index.tolist()
        filtered_trends = df_trend[df_trend["dataset"].isin(top_datasets)]
        
        # Create pivot table for plotting trends
        pivot_trend = filtered_trends.pivot(index="year", columns="dataset", values="count").fillna(0)
        
        # Plot each dataset trend
        for col in pivot_trend.columns:
            ax4.plot(pivot_trend.index, pivot_trend[col], marker='o', linewidth=2, label=col)
            
        ax4.set_title("Dataset Usage Trends Over Time", fontsize=14, fontweight='bold')
        ax4.set_xlabel("Year")
        ax4.set_ylabel("Number of Papers")
        ax4.legend(loc='upper left', bbox_to_anchor=(1, 1))
        ax4.grid(True, alpha=0.3)
    
    # 5. Dataset Extraction Confidence
    ax5 = fig.add_subplot(grid_rows, grid_cols, 5)
    sns.histplot(extractions_df["confidence"], bins=20, kde=True, ax=ax5)
    ax5.axvline(x=0.8, color='red', linestyle='--', label='High Confidence')
    ax5.set_title("Dataset Extraction Confidence Distribution", fontsize=14, fontweight='bold')
    ax5.set_xlabel("Confidence Score")
    ax5.set_ylabel("Count")
    ax5.legend()
    ax5.grid(axis='y', linestyle='--', alpha=0.7)
    
    # 6. Dataset Co-occurrence (if available)
    cooccurrence_plot_position = 6
    if len(analysis_results) >= 3 and "dataset1" in analysis_results[2].columns:
        df_cooccurrence = analysis_results[2]
        
        if len(df_cooccurrence) > 3:  # Only proceed if we have enough data
            ax6 = fig.add_subplot(grid_rows, grid_cols, cooccurrence_plot_position)
            
            # Take top co-occurrences for readability
            df_top_cooc = df_cooccurrence.sort_values("co_occurrence", ascending=False).head(20)
            
            # Create a matrix for the top datasets
            datasets = list(set(df_top_cooc["dataset1"].tolist() + df_top_cooc["dataset2"].tolist()))
            datasets = datasets[:10]  # Limit to 10 for readability
            
            matrix_size = len(datasets)
            matrix = np.zeros((matrix_size, matrix_size))
            
            # Map datasets to matrix indices
            dataset_to_idx = {datasets[i]: i for i in range(matrix_size)}
            
            # Fill the matrix
            for _, row in df_top_cooc.iterrows():
                d1, d2 = row["dataset1"], row["dataset2"]
                if d1 in dataset_to_idx and d2 in dataset_to_idx:
                    i, j = dataset_to_idx[d1], dataset_to_idx[d2]
                    matrix[i, j] = row["co_occurrence"]
                    matrix[j, i] = row["co_occurrence"]  # Symmetric
            
            # Plot the heatmap
            sns.heatmap(matrix, annot=True, fmt="g", cmap="YlGnBu", 
                        xticklabels=datasets, yticklabels=datasets, ax=ax6)
            ax6.set_title("Dataset Co-occurrence Matrix", fontsize=14, fontweight='bold')
        else:
            # If no co-occurrence data, skip this plot
            cooccurrence_plot_position -= 1
    else:
        # If co-occurrence results not available, skip this plot
        cooccurrence_plot_position -= 1
    
    # 7. Dataset Extraction Coverage by Source
    ax7 = fig.add_subplot(grid_rows, grid_cols, cooccurrence_plot_position + 1)
    extraction_by_source = extractions_df.groupby("source")["paper_id"].nunique()
    papers_by_source = papers_df.groupby("source")["paper_id"].nunique()
    
    source_coverage = pd.DataFrame({
        "papers_with_datasets": extraction_by_source,
        "total_papers": papers_by_source
    }).fillna(0)
    
    source_coverage["coverage_pct"] = (source_coverage["papers_with_datasets"] / 
                                     source_coverage["total_papers"] * 100)
    
    source_coverage["coverage_pct"].plot(kind="bar", ax=ax7)
    ax7.set_title("Dataset Extraction Coverage by Source", fontsize=14, fontweight='bold')
    ax7.set_xlabel("Source")
    ax7.set_ylabel("Coverage (%)")
    ax7.grid(axis='y', linestyle='--', alpha=0.7)
    
    # If we have LLM extractions, add additional plots
    if has_llm:
        # 8. Methods Extracted by LLM
        if "methods" in llm_extractions.columns:
            ax8 = fig.add_subplot(grid_rows, grid_cols, cooccurrence_plot_position + 2)
            
            # Extract all methods from the list column
            all_methods = []
            for methods in llm_extractions["methods"].dropna():
                if isinstance(methods, list):
                    all_methods.extend([m.strip() for m in methods if m.strip()])
            
            # Get top methods
            method_counts = pd.Series(all_methods).value_counts().head(15)
            
            sns.barplot(y=method_counts.index, x=method_counts.values, ax=ax8)
            ax8.set_title("Top Methods Extracted by LLM", fontsize=14, fontweight='bold')
            ax8.set_xlabel("Mention Count")
            ax8.set_ylabel("Method")
            ax8.grid(axis='x', linestyle='--', alpha=0.7)
        
        # 9. Contributions Extracted by LLM
        if "contributions" in llm_extractions.columns:
            ax9 = fig.add_subplot(grid_rows, grid_cols, cooccurrence_plot_position + 3)
            
            # Get the count of contributions per paper
            llm_extractions["contribution_count"] = llm_extractions["contributions"].apply(
                lambda x: len(x) if isinstance(x, list) else 0
            )
            
            sns.histplot(llm_extractions["contribution_count"], kde=True, ax=ax9)
            ax9.set_title("Distribution of Contributions per Paper", fontsize=14, fontweight='bold')
            ax9.set_xlabel("Number of Contributions")
            ax9.set_ylabel("Count")
            ax9.grid(axis='y', linestyle='--', alpha=0.7)
            
        # 10. Results Categories
        if "results" in llm_extractions.columns:
            ax10 = fig.add_subplot(grid_rows, grid_cols, cooccurrence_plot_position + 4)
            
            # Extract results categories or types
            result_types = []
            for results in llm_extractions["results"].dropna():
                if isinstance(results, list):
                    # Try to categorize results (this is a simplistic approach)
                    for result in results:
                        result = result.lower()
                        if "accuracy" in result:
                            result_types.append("Accuracy")
                        elif "precision" in result or "recall" in result or "f1" in result:
                            result_types.append("Precision/Recall")
                        elif "loss" in result:
                            result_types.append("Loss")
                        elif "error" in result:
                            result_types.append("Error Rate")
                        elif "performance" in result:
                            result_types.append("Performance")
                        elif "improvement" in result:
                            result_types.append("Improvement")
                        else:
                            result_types.append("Other")
            
            # Get top result types
            result_type_counts = pd.Series(result_types).value_counts()
            
            result_type_counts.plot(kind="pie", ax=ax10, autopct='%1.1f%%')
            ax10.set_title("Types of Results Reported", fontsize=14, fontweight='bold')
            ax10.set_ylabel("")
    
    # Adjust layout and save
    plt.tight_layout(pad=3.0, h_pad=3.0, w_pad=3.0)
    plt.savefig(dashboard_file, dpi=300, bbox_inches="tight")
    plt.close()
    
    print(f"Dashboard saved at: {dashboard_file}")
    return dashboard_file 