import duckdb
import pandas as pd
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

class DatabaseEngine:
    def __init__(self):
        # Initialize an in-memory DuckDB connection
        self.conn = duckdb.connect(database=':memory:')
        # Initialize the embedding model (lightweight model for fast local embedding)
        self.model = SentenceTransformer('all-MiniLM-L6-v2')
        # We will build a FAISS index
        self.index = None
        # Metadata storage to map FAISS vector IDs to (row_id, table_name, text)
        self.vector_metadata = []
        
    def register_tables(self, tables_dict: dict):
        """
        Registers a dictionary of Pandas DataFrames as DuckDB tables.
        Also builds the FAISS index for semantic search.
        """
        all_texts = []
        
        for table_name, df in tables_dict.items():
            # Register with DuckDB
            # We use the python variable name convention for DuckDB to auto-register
            # Alternatively, explicit registration:
            self.conn.register(table_name, df)
            
            # Identify text columns for embedding
            # Heuristic: object/string columns that are not completely empty
            text_cols = [col for col in df.columns if df[col].dtype == 'object' and col != 'row_id']
            
            # For this take-home, let's embed rows where text columns have significant length
            # E.g., transaction descriptions, notes, charges
            for _, row in df.iterrows():
                row_id = row['row_id']
                # Create a consolidated text representation of the row
                row_text_parts = []
                for col in text_cols:
                    val = row[col]
                    if pd.notna(val) and isinstance(val, str) and len(val) > 2:
                        row_text_parts.append(f"{col}: {val}")
                
                if row_text_parts:
                    combined_text = " | ".join(row_text_parts)
                    all_texts.append(combined_text)
                    self.vector_metadata.append({
                        "row_id": row_id,
                        "table_name": table_name,
                        "text": combined_text
                    })
        
        # Build FAISS index if we have text data
        if all_texts:
            print(f"Building vector index for {len(all_texts)} text entries...")
            embeddings = self.model.encode(all_texts, convert_to_numpy=True)
            dimension = embeddings.shape[1]
            # Simple L2 distance index
            self.index = faiss.IndexFlatL2(dimension)
            self.index.add(embeddings)
            print("Vector index built successfully.")

    def execute_sql(self, query: str) -> pd.DataFrame:
        """
        Execute a SQL query against the DuckDB instance.
        Returns the result as a pandas DataFrame.
        """
        try:
            result = self.conn.execute(query).df()
            return result
        except Exception as e:
            # We wrap it in a string to give the LLM the error message if it fails
            return pd.DataFrame({"error": [str(e)]})

    def semantic_search(self, query: str, top_k: int = 5) -> list:
        """
        Search for rows semantically similar to the query.
        Returns a list of dictionaries with row_id, table_name, text, and distance.
        """
        if self.index is None or len(self.vector_metadata) == 0:
            return []
            
        # Embed the query
        query_embedding = self.model.encode([query], convert_to_numpy=True)
        # Search the index
        distances, indices = self.index.search(query_embedding, top_k)
        
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx != -1:  # -1 means no result found in FAISS
                meta = self.vector_metadata[idx]
                results.append({
                    "row_id": meta["row_id"],
                    "table_name": meta["table_name"],
                    "text": meta["text"],
                    "distance": float(dist)
                })
                
        return results

    def get_schema_info(self) -> str:
        """
        Returns a string representation of the schema of all registered tables,
        including column names, types, and sample data.
        This is injected into the LLM prompt.
        """
        tables = self.conn.execute("SHOW TABLES").df()
        if tables.empty:
            return "No tables registered."
            
        schema_info = []
        for table_name in tables['name']:
            schema_info.append(f"Table: {table_name}")
            
            # Get column info
            columns = self.conn.execute(f"DESCRIBE {table_name}").df()
            col_str = ", ".join([f"{row['column_name']} ({row['column_type']})" for _, row in columns.iterrows()])
            schema_info.append(f"Columns: {col_str}")
            
            # Get sample rows
            samples = self.conn.execute(f"SELECT * FROM {table_name} LIMIT 3").df()
            schema_info.append("Sample Data:")
            schema_info.append(samples.to_string(index=False))
            schema_info.append("-" * 40)
            
        return "\n".join(schema_info)
