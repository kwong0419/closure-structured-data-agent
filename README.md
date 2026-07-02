# Closure Structured Data Agent

An AI-powered investigative agent capable of ingesting multiple messy data files (CSV, XLSX), building an internal schema representation, and answering complex, cross-file natural language queries with exact row-level citations.

## Tech Stack
- **Python 3.10+**
- **DuckDB**: Fast in-memory analytical SQL engine for querying DataFrames.
- **FAISS & SentenceTransformers**: Lightweight vector search for semantic/fuzzy text matching.
- **OpenAI (GPT-4o)**: Agent reasoning and tool calling.
- **Pandas**: Robust data loading and cleaning.

## Setup & Installation

1. Create a virtual environment and install dependencies:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

2. Set your OpenAI API key:
```bash
export OPENAI_API_KEY="your-api-key"
```
*(Alternatively, create a `.env` file in the root directory with `OPENAI_API_KEY="your-api-key"`)*

3. Generate the synthetic messy dataset (CSVs and Excel files):
```bash
python scripts/generate_synthetic_data.py
```
This will create a `data/` folder containing the required test files.

## Running the Agent

You can ask the agent any question using the CLI interface. It will automatically read all files in the `data/` directory, inject row tracking IDs, build the schemas and vector indexes, and then formulate an answer.

```bash
python main.py --query "Who did the suspect call most frequently in the 48 hours before each arrest?"
```

### Test Queries to Try:
Here are 5 diverse queries demonstrating the required capabilities:

1. **Lookup & Cross-File Join:** 
   `python main.py --query "What is the phone number for Marcus Williams in the contacts file?"`
2. **Aggregation:**
   `python main.py --query "What is the total dollar amount of financial transactions over $5,000?"`
3. **Semantic Search:**
   `python main.py --query "Find any financial transactions that look like payments for vehicles or cars."`
4. **Temporal Analysis & Cross-File Join (The Main Scenario):**
   `python main.py --query "Find the arrest dates for Elias Thorne in the jail bookings. Then, look at his outgoing calls in the 48 hours before each of his arrests. Who did he call most frequently?"`
5. **Pattern Detection:**
   `python main.py --query "Are there any phone numbers that appear in the outgoing calls but do not exist in the contacts list?"`

## Architecture Overview
- **Ingestion & Row IDs**: We use Pandas to load and clean messy data (dates, phone numbers). Crucially, we inject a globally unique string (e.g., `[filename.csv__Row_47]`) into a `row_id` column for every row.
- **Query Engine**: Data is registered as virtual tables in DuckDB. The LLM is given an `execute_sql` tool and instructed to *always* select the `row_id` column.
- **Semantic Search**: Text columns are concatenated and embedded using `all-MiniLM-L6-v2`. A local FAISS index allows the LLM to search for semantic concepts and retrieve matching `row_id`s.
- **Citations**: The LLM embeds the raw `[row_id]` brackets inline in its final answer. A post-processing regex extracts these, removes them from the prose, and groups them perfectly into the required `Sources:` format.

For the production scale architecture plan, see [SYSTEM_DESIGN.md](SYSTEM_DESIGN.md).
