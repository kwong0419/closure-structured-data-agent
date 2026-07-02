import os
import argparse
from src.ingestion import load_data_directory
from src.database import DatabaseEngine
from src.agent import StructuredDataAgent
from dotenv import load_dotenv

def main():
    parser = argparse.ArgumentParser(description="Closure Structured Data Agent")
    parser.add_argument("--data-dir", type=str, default="data", help="Directory containing data files")
    parser.add_argument("--query", type=str, required=True, help="The question to ask the agent")
    args = parser.parse_args()

    # Load environment variables (e.g. OPENAI_API_KEY)
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY"):
        print("Error: OPENAI_API_KEY environment variable not set. Please set it in a .env file or export it.")
        return

    print(f"Loading data from '{args.data_dir}'...")
    if not os.path.exists(args.data_dir):
        print(f"Error: Directory '{args.data_dir}' does not exist.")
        return
        
    tables = load_data_directory(args.data_dir)
    
    if not tables:
        print("No valid CSV or XLSX files found in the directory.")
        return
        
    print(f"Successfully loaded {len(tables)} tables:")
    for t in tables.keys():
        print(f" - {t}")
        
    print("\nInitializing Database Engine and building Vector Index...")
    db_engine = DatabaseEngine()
    db_engine.register_tables(tables)
    
    print("\nInitializing Agent...")
    agent = StructuredDataAgent(db_engine)
    
    print(f"\nQuestion: {args.query}")
    print("-" * 50)
    print("Agent is thinking...\n")
    
    result = agent.run_query(args.query)
    
    print("\n" + "=" * 50)
    print("FINAL ANSWER")
    print("=" * 50)
    print(result)

if __name__ == "__main__":
    main()
