"""
Enhanced knowledge graph builder module.
Builds a Neo4j knowledge graph from research paper data.
"""

import pandas as pd
import numpy as np
from py2neo import Graph, Node, Relationship
from tqdm import tqdm
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class KnowledgeGraphBuilder:
    """Builder class for the research knowledge graph."""
    
    def __init__(self, uri="bolt://localhost:7687", user="neo4j", password="password123"):
        """Initialize the graph connection."""
        self.uri = uri
        self.user = user
        self.password = password
        self.graph = None
        self._connect()
    
    def _connect(self):
        """Establish connection to Neo4j."""
        try:
            self.graph = Graph(self.uri, auth=(self.user, self.password))
            logger.info("✅ Connected to Neo4j successfully!")
        except Exception as e:
            logger.error(f"❌ Error connecting to Neo4j: {e}")
            raise
    
    def create_indexes(self):
        """Create indexes for better performance."""
        indexes = [
            ("CREATE INDEX paper_id_index IF NOT EXISTS FOR (p:Paper) ON (p.paper_id)"),
            ("CREATE INDEX dataset_name_index IF NOT EXISTS FOR (d:Dataset) ON (d.name)"),
            ("CREATE INDEX method_name_index IF NOT EXISTS FOR (m:Method) ON (m.name)"),
            ("CREATE INDEX source_name_index IF NOT EXISTS FOR (s:Source) ON (s.name)"),
            ("CREATE INDEX year_value_index IF NOT EXISTS FOR (y:Year) ON (y.value)"),
            ("CREATE INDEX author_name_index IF NOT EXISTS FOR (a:Author) ON (a.name)")
        ]
        
        for index_query in indexes:
            try:
                self.graph.run(index_query)
            except Exception as e:
                logger.warning(f"Index creation error: {e}")
    
    def clear_existing_data(self):
        """Clear all existing data in the graph."""
        try:
            logger.info("🧹 Clearing existing data in Neo4j...")
            self.graph.run("MATCH (n) DETACH DELETE n")
            logger.info("✅ Database cleared")
        except Exception as e:
            logger.error(f"Error clearing database: {e}")
            raise
    
    def build_knowledge_graph(self, papers_df, extractions_df=None, llm_extractions_df=None, clear_existing=False):
        """
        Build the Neo4j knowledge graph.
        
        Parameters:
            papers_df (DataFrame): Dataframe with paper information
            extractions_df (DataFrame): Dataframe with dataset extractions
            llm_extractions_df (DataFrame): Dataframe with LLM-based extractions
            clear_existing (bool): Whether to clear existing data
        
        Returns:
            dict: Statistics about the graph construction
        """
        logger.info("🔄 Building Knowledge Graph...")
        
        # Clear existing data if requested
        if clear_existing:
            self.clear_existing_data()
        
        # Create indexes for performance
        self.create_indexes()
        
        # Counters for statistics
        stats = {
            "papers": 0,
            "datasets": 0,
            "methods": 0,
            "authors": 0,
            "dataset_relationships": 0,
            "method_relationships": 0
        }
        
        # 1. Create Source nodes
        sources = papers_df["source"].unique()
        for source in sources:
            source_node = Node("Source", name=source)
            self.graph.merge(source_node, "Source", "name")
        
        # 2. Create Year nodes
        years = [y for y in papers_df["year"].unique() if pd.notna(y)]
        for year in years:
            year_node = Node("Year", value=int(year))
            self.graph.merge(year_node, "Year", "value")
        
        # 3. Process papers
        for i, paper in tqdm(papers_df.iterrows(), total=len(papers_df), desc="Creating paper nodes"):
            paper_id = paper["paper_id"]
            title = paper["title"]
            source = paper["source"]
            year = paper["year"]
            
            # Skip papers without ID
            if not paper_id:
                continue
            
            # Create Paper node
            paper_node = Node("Paper", 
                              paper_id=paper_id,
                              title=title,
                              abstract=paper["abstract"] if isinstance(paper["abstract"], str) else "")
            
            # Add additional properties if available
            if isinstance(paper.get("citation_count"), (int, float)) and not np.isnan(paper["citation_count"]):
                paper_node["citation_count"] = int(paper["citation_count"])
            
            if isinstance(paper.get("reference_count"), (int, float)) and not np.isnan(paper["reference_count"]):
                paper_node["reference_count"] = int(paper["reference_count"])
            
            # Create main paper node
            self.graph.merge(paper_node, "Paper", "paper_id")
            stats["papers"] += 1
            
            # Connect to Source
            source_node = self.graph.nodes.match("Source", name=source).first()
            if source_node:
                rel = Relationship(paper_node, "PUBLISHED_IN", source_node)
                self.graph.merge(rel)
            
            # Connect to Year if available
            if pd.notna(year):
                year_node = self.graph.nodes.match("Year", value=int(year)).first()
                if year_node:
                    rel = Relationship(paper_node, "PUBLISHED_YEAR", year_node)
                    self.graph.merge(rel)
            
            # Connect to Authors if available
            if isinstance(paper.get("authors"), list):
                for author_name in paper["authors"]:
                    if author_name and isinstance(author_name, str):
                        author_node = Node("Author", name=author_name)
                        self.graph.merge(author_node, "Author", "name")
                        stats["authors"] += 1
                        rel = Relationship(author_node, "AUTHORED", paper_node)
                        self.graph.merge(rel)
        
        # 4. Process dataset extractions (if provided)
        if extractions_df is not None:
            for i, row in tqdm(extractions_df.iterrows(), total=len(extractions_df), desc="Creating dataset relationships"):
                paper_id = row["paper_id"]
                dataset_name = row["dataset"]
                confidence = row["confidence"]
                
                paper_node = self.graph.nodes.match("Paper", paper_id=paper_id).first()
                if not paper_node:
                    continue
                
                # Create Dataset node
                dataset_node = Node("Dataset", name=dataset_name)
                self.graph.merge(dataset_node, "Dataset", "name")
                stats["datasets"] += 1
                
                # Create relationship with confidence property
                rel = Relationship(paper_node, "USES_DATASET", dataset_node, confidence=confidence)
                self.graph.merge(rel)
                stats["dataset_relationships"] += 1
        
        # 5. Process LLM extractions (if provided)
        if llm_extractions_df is not None:
            for i, row in tqdm(llm_extractions_df.iterrows(), total=len(llm_extractions_df), desc="Processing LLM extractions"):
                paper_id = row["paper_id"]
                
                paper_node = self.graph.nodes.match("Paper", paper_id=paper_id).first()
                if not paper_node:
                    continue
                
                # Add datasets from LLM
                if isinstance(row.get("datasets"), list):
                    for dataset_name in row["datasets"]:
                        if dataset_name and isinstance(dataset_name, str):
                            dataset_node = Node("Dataset", name=dataset_name)
                            self.graph.merge(dataset_node, "Dataset", "name")
                            stats["datasets"] += 1
                            
                            # Create relationship (use high confidence for LLM extractions)
                            rel = Relationship(paper_node, "USES_DATASET", dataset_node, confidence=0.9, source="llm")
                            self.graph.merge(rel)
                            stats["dataset_relationships"] += 1
                
                # Add methods from LLM
                if isinstance(row.get("methods"), list):
                    for method_name in row["methods"]:
                        if method_name and isinstance(method_name, str):
                            method_node = Node("Method", name=method_name)
                            self.graph.merge(method_node, "Method", "name")
                            stats["methods"] += 1
                            
                            # Create relationship
                            rel = Relationship(paper_node, "USES_METHOD", method_node)
                            self.graph.merge(rel)
                            stats["method_relationships"] += 1
                
                # Add results as properties to the paper node
                if isinstance(row.get("results"), str) and row["results"]:
                    paper_node["results"] = row["results"]
                    self.graph.push(paper_node)
                
                # Add contributions as properties to the paper node
                if isinstance(row.get("contributions"), list) and row["contributions"]:
                    paper_node["contributions"] = ", ".join(row["contributions"])
                    self.graph.push(paper_node)
        
        # Log statistics
        logger.info(f"✅ Knowledge Graph Built:")
        for key, value in stats.items():
            logger.info(f"  - {key}: {value}")
        
        return stats
    
    def run_stats_query(self):
        """Run a query to get basic stats about the graph."""
        stats = {}
        
        # Get node counts by label
        node_query = """
        MATCH (n)
        WITH labels(n)[0] AS node_type, count(n) AS count
        RETURN node_type, count
        ORDER BY count DESC
        """
        
        # Get relationship counts by type
        rel_query = """
        MATCH ()-[r]->()
        WITH type(r) AS rel_type, count(r) AS count
        RETURN rel_type, count
        ORDER BY count DESC
        """
        
        try:
            node_results = self.graph.run(node_query).data()
            rel_results = self.graph.run(rel_query).data()
            
            stats["nodes"] = {row["node_type"]: row["count"] for row in node_results}
            stats["relationships"] = {row["rel_type"]: row["count"] for row in rel_results}
            
            return stats
        except Exception as e:
            logger.error(f"Error running stats query: {e}")
            return {}

# Create a wrapper function to match the imported function name in your main script
def build_knowledge_graph(papers_df, extractions_df, graph, clear_existing=False, llm_extractions=None):
    """
    Wrapper function to build a knowledge graph using the KnowledgeGraphBuilder class.
    This maintains compatibility with the existing code that imports 'build_knowledge_graph'.
    
    Parameters:
        papers_df (DataFrame): DataFrame with paper information
        extractions_df (DataFrame): DataFrame with dataset extractions
        graph (Graph): py2neo Graph object (connected to Neo4j)
        clear_existing (bool): Whether to clear existing data
        llm_extractions (DataFrame): DataFrame with LLM-based extractions
    
    Returns:
        tuple: (paper_count, dataset_count, relationship_count)
    """
    # Create a temporary builder using the provided graph
    # We'll bypass the normal initialization that creates a new graph connection
    builder = KnowledgeGraphBuilder.__new__(KnowledgeGraphBuilder)
    builder.graph = graph
    
    # Build the knowledge graph using the class method
    stats = builder.build_knowledge_graph(
        papers_df=papers_df,
        extractions_df=extractions_df,
        llm_extractions_df=llm_extractions,
        clear_existing=clear_existing
    )
    
    # Return the counts needed by the calling code
    return (
        stats.get("papers", 0),
        stats.get("datasets", 0),
        stats.get("dataset_relationships", 0) + stats.get("method_relationships", 0)
    )