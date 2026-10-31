"""
Advanced queries module for analyzing the ML research knowledge graph with deeper analytical insights.
"""

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from tqdm import tqdm
import numpy as np
import logging

logger = logging.getLogger(__name__)

class KGQueryEngine:
    """
    Class for querying and analyzing the knowledge graph.
    """
    
    def __init__(self, graph_connection, config):
        """
        Initialize with Neo4j graph connection and configuration.
        
        Args:
            graph_connection: Neo4j graph connection object
            config (dict): Configuration dictionary
        """
        self.graph = graph_connection
        self.config = config
    
    def run_query(self, query, params=None):
        """
        Run a Cypher query against the Neo4j graph.
        
        Args:
            query (str): Cypher query
            params (dict): Optional parameters for the query
            
        Returns:
            list: Result records as dictionaries
        """
        try:
            if params:
                result = self.graph.run(query, **params)
            else:
                result = self.graph.run(query)
            return result.data()
        except Exception as e:
            print(f"❌ Query error: {e}")
            print(f"Query: {query}")
            return []
    
    def get_top_datasets(self, limit=10):
        """
        Get the most frequently used datasets in the papers.
        
        Returns:
            pandas.DataFrame: DataFrame with dataset usage counts.
        """
        query = """
        MATCH (p:Paper)-[r:USES_DATASET]->(d:Dataset)
        WITH d.name AS dataset, count(p) AS usage_count
        RETURN dataset, usage_count
        ORDER BY usage_count DESC
        LIMIT $limit
        """
        result = self.run_query(query, {"limit": limit})
        return pd.DataFrame(result) if result else pd.DataFrame(columns=["dataset", "usage_count"])
    
    def get_dataset_trends_by_year(self, top_n=5):
        """
        Get the usage trends of top datasets over the years.
        
        Returns:
            pandas.DataFrame: DataFrame with dataset usage by year.
        """
        top_datasets_query = """
        MATCH (p:Paper)-[r:USES_DATASET]->(d:Dataset)
        WITH d.name AS dataset, count(p) AS usage_count
        RETURN dataset
        ORDER BY usage_count DESC
        LIMIT $limit
        """
        top_datasets = [record["dataset"] for record in self.run_query(top_datasets_query, {"limit": top_n})]
        if not top_datasets:
            return pd.DataFrame(columns=["year", "dataset", "count"])
        trends_query = """
        MATCH (p:Paper)-[:USES_DATASET]->(d:Dataset)
        WHERE d.name IN $datasets
        MATCH (p)-[:PUBLISHED_YEAR]->(y:Year)
        WITH y.value AS year, d.name AS dataset, count(p) AS count
        RETURN year, dataset, count
        ORDER BY year, count DESC
        """
        result = self.run_query(trends_query, {"datasets": top_datasets})
        return pd.DataFrame(result) if result else pd.DataFrame(columns=["year", "dataset", "count"])
    
    def get_dataset_cooccurrence(self, min_count=2):
        """
        Get co-occurrence patterns between datasets.
        
        Returns:
            pandas.DataFrame: DataFrame with dataset co-occurrences.
        """
        query = """
        MATCH (p:Paper)-[:USES_DATASET]->(d1:Dataset)
        MATCH (p)-[:USES_DATASET]->(d2:Dataset)
        WHERE d1.name < d2.name
        WITH d1.name AS dataset1, d2.name AS dataset2, count(p) AS co_occurrence
        WHERE co_occurrence >= $min_count
        RETURN dataset1, dataset2, co_occurrence
        ORDER BY co_occurrence DESC
        """
        result = self.run_query(query, {"min_count": min_count})
        return pd.DataFrame(result) if result else pd.DataFrame(columns=["dataset1", "dataset2", "co_occurrence"])
    
    def get_authors_with_most_datasets(self, limit=10):
        """
        Get authors who work with the most diverse set of datasets.
        
        Returns:
            pandas.DataFrame: DataFrame with authors and their dataset diversity.
        """
        query = """
        MATCH (a:Author)-[:AUTHORED]->(p:Paper)-[:USES_DATASET]->(d:Dataset)
        WITH a.name AS author, count(DISTINCT d.name) AS dataset_diversity,
             collect(DISTINCT d.name) AS datasets
        RETURN author, dataset_diversity, datasets
        ORDER BY dataset_diversity DESC
        LIMIT $limit
        """
        result = self.run_query(query, {"limit": limit})
        return pd.DataFrame(result) if result else pd.DataFrame(columns=["author", "dataset_diversity", "datasets"])
    
    def get_paper_methods_datasets(self, limit=10):
        """
        Get papers with their methods and datasets (combining from node properties).
        
        Returns:
            pandas.DataFrame: DataFrame with papers, their methods and datasets.
        """
        query = """
        MATCH (p:Paper)-[:USES_DATASET]->(d:Dataset)
        WHERE p.methods IS NOT NULL
        WITH p.title AS title, p.methods AS methods, collect(DISTINCT d.name) AS datasets
        RETURN title, methods, datasets
        LIMIT $limit
        """
        result = self.run_query(query, {"limit": limit})
        return pd.DataFrame(result) if result else pd.DataFrame(columns=["title", "methods", "datasets"])
    
    def get_method_dataset_relationships(self, top_methods=5):
        """
        Analyze which methods are commonly used with which datasets.
        
        Returns:
            pandas.DataFrame: DataFrame with method-dataset relationships.
        """
        query = """
        MATCH (p:Paper)
        WHERE p.methods IS NOT NULL
        MATCH (p)-[:USES_DATASET]->(d:Dataset)
        UNWIND p.methods AS method
        WITH method, d.name AS dataset, count(*) AS frequency
        RETURN method, dataset, frequency
        ORDER BY frequency DESC
        """
        result = self.run_query(query)
        return pd.DataFrame(result) if result else pd.DataFrame(columns=["method", "dataset", "frequency"])
    
    # New Analytical Queries
    
    def get_method_dataset_combinations(self, min_frequency=3):
        """
        Identify influential method-dataset combinations.
        
        Returns:
            pandas.DataFrame: DataFrame with method-dataset combinations meeting the frequency threshold.
        """
        query = """
        MATCH (p:Paper)-[:USES_DATASET]->(d:Dataset)
        MATCH (p)-[:USES_METHOD]->(m:Method)
        WITH d.name AS dataset, m.name AS method, count(p) AS frequency
        WHERE frequency >= $min_frequency
        RETURN method, dataset, frequency
        ORDER BY frequency DESC
        """
        result = self.run_query(query, {"min_frequency": min_frequency})
        return pd.DataFrame(result) if result else pd.DataFrame(columns=["method", "dataset", "frequency"])
    
    def get_method_trends_by_year(self):
        """
        Analyze evolution of methods over the years.
        
        Returns:
            pandas.DataFrame: DataFrame with methods used per year.
        """
        query = """
        MATCH (p:Paper)-[:USES_METHOD]->(m:Method)
        MATCH (p)-[:PUBLISHED_YEAR]->(y:Year)
        WITH y.value AS year, m.name AS method, count(p) AS papers
        RETURN year, method, papers
        ORDER BY year, papers DESC
        """
        result = self.run_query(query)
        return pd.DataFrame(result) if result else pd.DataFrame(columns=["year", "method", "papers"])
    
    def get_author_influence(self, min_papers=3):
        """
        Identify influential authors based on the diversity of datasets used and number of papers.
        
        Returns:
            pandas.DataFrame: DataFrame with authors, total papers, and dataset diversity.
        """
        query = """
        MATCH (a:Author)-[:AUTHORED]->(p:Paper)-[:USES_DATASET]->(d:Dataset)
        WITH a.name AS author, count(p) AS total_papers, count(DISTINCT d.name) AS dataset_diversity
        WHERE total_papers >= $min_papers
        RETURN author, total_papers, dataset_diversity
        ORDER BY dataset_diversity DESC, total_papers DESC
        """
        result = self.run_query(query, {"min_papers": min_papers})
        return pd.DataFrame(result) if result else pd.DataFrame(columns=["author", "total_papers", "dataset_diversity"])
    
    def get_collaboration_network(self, min_shared_datasets=2):
        """
        Detect collaborative communities by identifying pairs of authors with multiple shared datasets.
        
        Returns:
            pandas.DataFrame: DataFrame with author pairs and count of shared datasets.
        """
        query = """
        MATCH (a1:Author)-[:AUTHORED]->(p1:Paper)-[:USES_DATASET]->(d:Dataset)<-[:USES_DATASET]-(p2:Paper)<-[:AUTHORED]-(a2:Author)
        WHERE a1 <> a2
        WITH a1.name AS author1, a2.name AS author2, count(DISTINCT d.name) AS shared_datasets
        WHERE shared_datasets >= $min_shared_datasets
        RETURN author1, author2, shared_datasets
        ORDER BY shared_datasets DESC
        """
        result = self.run_query(query, {"min_shared_datasets": min_shared_datasets})
        return pd.DataFrame(result) if result else pd.DataFrame(columns=["author1", "author2", "shared_datasets"])
    
    def get_dataset_transition_patterns(self):
        """
        Track dataset transition patterns over time by analyzing how researchers move from one dataset to another.
        
        Returns:
            pandas.DataFrame: DataFrame with first and next datasets, count of authors, and total transitions.
        """
        query = """
        MATCH (a:Author)-[:AUTHORED]->(p1:Paper)-[:USES_DATASET]->(d1:Dataset)
        MATCH (a)-[:AUTHORED]->(p2:Paper)-[:USES_DATASET]->(d2:Dataset)
        MATCH (p1)-[:PUBLISHED_YEAR]->(y1:Year)
        MATCH (p2)-[:PUBLISHED_YEAR]->(y2:Year)
        WHERE d1.name <> d2.name AND y1.value < y2.value
        WITH a.name AS author, d1.name AS first_dataset, d2.name AS next_dataset, count(*) AS transitions
        RETURN first_dataset, next_dataset, count(author) AS authors, sum(transitions) AS total_transitions
        ORDER BY total_transitions DESC
        """
        result = self.run_query(query)
        return pd.DataFrame(result) if result else pd.DataFrame(columns=["first_dataset", "next_dataset", "authors", "total_transitions"])
    
    def run_all_queries(self):
        """
        Run all predefined queries (both descriptive and analytical) and return the results.
        
        Returns:
            dict: Dictionary containing all query results.
        """
        logger.info("📊 Running knowledge graph queries...")
        results = {}
        # Descriptive Queries
        logger.info("Running descriptive queries...")
        results["Top Datasets"] = self.get_top_datasets(limit=10)
        results["Dataset Trends"] = self.get_dataset_trends_by_year(top_n=5)
        results["Dataset Co-occurrence"] = self.get_dataset_cooccurrence(min_count=2)
        results["Author Dataset Diversity"] = self.get_authors_with_most_datasets(limit=10)
        results["Paper Methods Datasets"] = self.get_paper_methods_datasets(limit=10)
        results["Method Dataset Relationships"] = self.get_method_dataset_relationships(top_methods=5)
        # Analytical Queries
        logger.info("Running analytical queries...")
        results["Method-Dataset Combinations"] = self.get_method_dataset_combinations(min_frequency=3)
        results["Method Trends by Year"] = self.get_method_trends_by_year()
        results["Author Influence"] = self.get_author_influence(min_papers=3)
        results["Collaboration Network"] = self.get_collaboration_network(min_shared_datasets=2)
        results["Dataset Transition Patterns"] = self.get_dataset_transition_patterns()
        logger.info("✅ All queries completed")
        return results
    
    def visualize_query_results(self, results):
        """
        Visualize the results from the queries.
        
        Args:
            results (dict): Dictionary containing query results.
        """
        # Visualization for descriptive queries
        if "Top Datasets" in results and not results["Top Datasets"].empty:
            plt.figure(figsize=(12, 6))
            sns.barplot(x="usage_count", y="dataset", data=results["Top Datasets"].head(15))
            plt.title("Top Datasets by Usage in Papers")
            plt.tight_layout()
            plt.show()
        
        if "Dataset Trends" in results and not results["Dataset Trends"].empty:
            plt.figure(figsize=(12, 6))
            pivot_df = results["Dataset Trends"].pivot(index="year", columns="dataset", values="count").fillna(0)
            for col in pivot_df.columns[:10]:
                plt.plot(pivot_df.index, pivot_df[col], marker='o', label=col)
            plt.title("Dataset Usage Trends Over Time")
            plt.xlabel("Year")
            plt.ylabel("Number of Papers")
            plt.legend(loc='upper left', bbox_to_anchor=(1, 1))
            plt.grid(True, alpha=0.3)
            plt.tight_layout()
            plt.show()
        
        if "Dataset Co-occurrence" in results and not results["Dataset Co-occurrence"].empty:
            co_data = results["Dataset Co-occurrence"]
            all_datasets = sorted(list({row for record in co_data.to_dict(orient="records") 
                                        for row in [record.get("dataset1"), record.get("dataset2")]}))
            matrix = np.zeros((len(all_datasets), len(all_datasets)))
            for _, row in co_data.iterrows():
                i = all_datasets.index(row["dataset1"])
                j = all_datasets.index(row["dataset2"])
                matrix[i, j] = row["co_occurrence"]
                matrix[j, i] = row["co_occurrence"]
            plt.figure(figsize=(12, 10))
            mask = np.triu(np.ones_like(matrix, dtype=bool))
            sns.heatmap(matrix, xticklabels=all_datasets, yticklabels=all_datasets,
                        annot=True, cmap="YlGnBu", mask=mask)
            plt.title("Dataset Co-occurrence Patterns")
            plt.tight_layout()
            plt.show()
        
        if "Method Dataset Relationships" in results and not results["Method Dataset Relationships"].empty:
            method_counts = results["Method Dataset Relationships"].groupby("method")["frequency"].sum()
            top_methods = method_counts.sort_values(ascending=False).head(5).index.tolist()
            filtered_data = results["Method Dataset Relationships"][results["Method Dataset Relationships"]["method"].isin(top_methods)]
            plt.figure(figsize=(14, 8))
            g = sns.catplot(x="method", y="frequency", hue="dataset", data=filtered_data, 
                            kind="bar", height=6, aspect=2)
            g.set_xticklabels(rotation=45, ha="right")
            plt.title("Top Methods and Their Associated Datasets")
            plt.tight_layout()
            plt.show()
        
        # Visualization for analytical queries
        if "Method-Dataset Combinations" in results and not results["Method-Dataset Combinations"].empty:
            plt.figure(figsize=(12, 6))
            sns.barplot(x="frequency", y="method", data=results["Method-Dataset Combinations"].head(10))
            plt.title("Influential Method-Dataset Combinations")
            plt.xlabel("Co-occurrence Count")
            plt.ylabel("Method")
            plt.tight_layout()
            plt.show()
        
        if "Method Trends by Year" in results and not results["Method Trends by Year"].empty:
            plt.figure(figsize=(12, 6))
            pivot_trend = results["Method Trends by Year"].pivot(index="year", columns="method", values="papers").fillna(0)
            for col in pivot_trend.columns[:10]:
                plt.plot(pivot_trend.index, pivot_trend[col], marker='o', label=col)
            plt.title("Evolution of Methods Over Time")
            plt.xlabel("Year")
            plt.ylabel("Number of Papers")
            plt.legend(loc='upper left', bbox_to_anchor=(1, 1))
            plt.grid(True, alpha=0.3)
            plt.tight_layout()
            plt.show()
        
        if "Author Influence" in results and not results["Author Influence"].empty:
            plt.figure(figsize=(12, 6))
            sns.barplot(x="total_papers", y="author", data=results["Author Influence"].head(10))
            plt.title("Influential Authors by Total Papers and Dataset Diversity")
            plt.xlabel("Total Papers")
            plt.ylabel("Author")
            plt.tight_layout()
            plt.show()
        
        if "Collaboration Network" in results and not results["Collaboration Network"].empty:
            plt.figure(figsize=(12, 6))
            sns.barplot(x="shared_datasets", y="author1", data=results["Collaboration Network"].head(10))
            plt.title("Top Collaborative Author Pairs (by Shared Datasets)")
            plt.xlabel("Shared Datasets")
            plt.ylabel("Author Pair (Author1)")
            plt.tight_layout()
            plt.show()
        
        if "Dataset Transition Patterns" in results and not results["Dataset Transition Patterns"].empty:
            plt.figure(figsize=(12, 6))
            sns.barplot(x="total_transitions", y="first_dataset", data=results["Dataset Transition Patterns"].head(10))
            plt.title("Dataset Transition Patterns")
            plt.xlabel("Total Transitions")
            plt.ylabel("Initial Dataset")
            plt.tight_layout()
            plt.show()


def run_advanced_queries(graph, config=None):
    """
    Run a set of advanced queries on the knowledge graph.
    
    Args:
        graph: Neo4j graph connection.
        config: Optional configuration dictionary.
        
    Returns:
        dict: Dictionary of query results as DataFrames.
    """
    if config is None:
        config = {}
    query_engine = KGQueryEngine(graph, config)
    results = query_engine.run_all_queries()
    return results


if __name__ == "__main__":
    # Example usage:
    # Replace `graph` with your actual Neo4j connection and set up your config as needed.
    graph = None  # Your Neo4j connection here
    config = {}
    analysis_results = run_advanced_queries(graph, config)
    
    logger.info("Running advanced queries and saving results...")
    for query_name, result_df in analysis_results.items():
        if not result_df.empty:
            print(f"\n{query_name}:")
            try:
                display(result_df.head(10))
            except Exception as e:
                print(result_df.head(10))
            result_path = f"../results/{query_name.lower().replace(' ', '_')}.csv"
            result_df.to_csv(result_path, index=False)
            logger.info(f"Saved {query_name} results to {result_path}")
            
            # Interpret the results for inclusion in your report:
            if query_name == "Top Datasets":
                top_dataset = result_df.iloc[0]["dataset"]
                usage_count = result_df.iloc[0]["usage_count"]
                interpretation = f"The dataset '{top_dataset}' is the most used with {usage_count} papers, highlighting its dominance in current ML research."
                print("Interpretation:", interpretation)
            
            elif query_name == "Dataset Trends":
                peak_year = result_df.loc[result_df["count"].idxmax()]["year"]
                interpretation = f"Dataset usage peaked in the year {peak_year}, which could correspond to a surge in research activity or the introduction of a novel dataset."
                print("Interpretation:", interpretation)
            
            elif query_name == "Dataset Co-occurrence":
                top_pair = result_df.iloc[0]
                interpretation = f"The datasets '{top_pair['dataset1']}' and '{top_pair['dataset2']}' co-occur most frequently, suggesting they are often used in tandem."
                print("Interpretation:", interpretation)
            
            elif query_name == "Author Dataset Diversity":
                top_author = result_df.iloc[0]
                interpretation = f"Author '{top_author['author']}' uses {top_author['dataset_diversity']} distinct datasets, indicating a broad and versatile research portfolio."
                print("Interpretation:", interpretation)
            
            elif query_name == "Paper Methods Datasets":
                interpretation = "The combination of methods and datasets in these papers provides insights into prevalent research practices and emerging trends."
                print("Interpretation:", interpretation)
            
            elif query_name == "Method Dataset Relationships":
                top_rel = result_df.iloc[0]
                interpretation = f"The method '{top_rel['method']}' in conjunction with dataset '{top_rel['dataset']}' appears frequently ({top_rel['frequency']} times), underscoring a strong methodological link."
                print("Interpretation:", interpretation)
            
            elif query_name == "Method-Dataset Combinations":
                top_combo = result_df.iloc[0]
                interpretation = f"Method '{top_combo['method']}' combined with dataset '{top_combo['dataset']}' is highly influential, with a co-occurrence frequency of {top_combo['frequency']}."
                print("Interpretation:", interpretation)
            
            elif query_name == "Method Trends by Year":
                peak_method_year = result_df.loc[result_df["papers"].idxmax()]
                interpretation = f"The method '{peak_method_year['method']}' peaked in {peak_method_year['year']} with {peak_method_year['papers']} papers, suggesting a trend shift during that period."
                print("Interpretation:", interpretation)
            
            elif query_name == "Author Influence":
                top_influential = result_df.iloc[0]
                interpretation = f"Author '{top_influential['author']}' is highly influential with {top_influential['total_papers']} papers and a dataset diversity of {top_influential['dataset_diversity']}."
                print("Interpretation:", interpretation)
            
            elif query_name == "Collaboration Network":
                top_collab = result_df.iloc[0]
                interpretation = f"The author pair '{top_collab['author1']}' and '{top_collab['author2']}' share {top_collab['shared_datasets']} datasets, indicating a strong collaborative link."
                print("Interpretation:", interpretation)
            
            elif query_name == "Dataset Transition Patterns":
                top_transition = result_df.iloc[0]
                interpretation = f"Researchers most frequently transition from '{top_transition['first_dataset']}' to '{top_transition['next_dataset']}', with a total of {top_transition['total_transitions']} transitions."
                print("Interpretation:", interpretation)
    logger.info("Analysis complete.")
