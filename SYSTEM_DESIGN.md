# System Design: Production-Scale Structured Data Agent

## Objective
Design a scalable architecture to support hundreds of massive files (500K+ rows) per case, concurrent queries from multiple investigators, incremental ingestion, and strict, undeniable auditability.

## 1. Overall Architecture & Data Flow

1. **Upload & Queue:** Investigators upload files via a Web App (React/Next.js). The backend (FastAPI/Go) uploads raw files to secure Blob Storage (AWS S3 / Azure Blob) and queues an ingestion task in a Message Broker (Kafka / Celery / SQS).
2. **Distributed Ingestion Workers:** Background workers pick up the files, clean the data (normalize phone numbers, standardize dates), inject globally unique UUID-based `row_id`s, and infer schema.
3. **Storage Tiering:** 
   - Cleaned structured data is loaded into a distributed OLAP database (Snowflake, BigQuery, or ClickHouse).
   - Text columns are embedded using a managed embedding model and pushed to a scalable Vector Database (Pinecone, Milvus, or Qdrant).
4. **Query Engine (Agent):** The investigator asks a question. The request goes to an Agent Orchestrator (LangGraph / AutoGen / robust custom loop).
5. **Tool Execution:** The Agent queries Snowflake (via SQL) and the Vector DB. 
6. **Synthesis & Provenance:** The LLM generates the response with inline UUIDs. The backend parses the UUIDs, formats the sources, and returns the data to the investigator's UI.

## 2. Storage & Indexing Strategy

- **Structured Data:** Use **ClickHouse** or **Snowflake**. These OLAP engines can easily join 500K row tables in milliseconds and support concurrent analytical queries across thousands of investigators.
- **Semantic Data (Vector Store):** Use **Milvus** or **Qdrant**. Instead of embedding entire rows blindly, we only embed text-heavy columns (e.g., transaction descriptions, investigator notes). The metadata payload for every vector must contain the table name and the strict `row_id` UUID.
- **Incremental Ingestion:** When a new file is uploaded mid-investigation, the ingest worker assigns new UUIDs and does an `INSERT` into the OLAP DB and Vector DB. Because the UUIDs are globally unique, it will never conflict with previous uploads, and the LLM can query the newly available data immediately.

## 3. Citation Tracking (Row-Level Provenance)

The fundamental requirement of law enforcement tooling is absolute auditability.
- **The Concept:** Metadata decoration is not enough. We inject a hard UUID (e.g., `row_123e4567-e89b-12d3`) into the actual dataframe at the very first step of ingestion. 
- **The Flow:** This UUID is set as a Primary Key in Snowflake and as the Vector ID in Milvus. 
- **The Constraint:** The LLM is system-prompted (and programmatically restricted) to *always* retrieve the UUID column in any SQL execution or semantic search. 
- **The Output:** The LLM injects `[row_123e4567-e89b-12d3]` directly into its generated text. A determinisitic backend service strips these UUIDs, queries the original file manifest, and renders a 100% accurate, clickable "Sources" UI for the investigator.

## 4. Query Planning & Multi-Step Reasoning

At scale, an LLM cannot fit the entire schema or data into context.
- **Agent Framework:** We utilize a ReAct (Reasoning and Acting) framework.
- **Routing:** 
  1. The Agent first uses a `get_schema` tool. To save context, it uses a RAG approach on the schema itself (if a case has 500 tables, it asks "Which tables are related to finance?" and gets back only the relevant schema).
  2. For hard numbers and dates ("total amount", "between June and July"), the Agent executes SQL.
  3. For fuzzy concepts ("looks like a bribe"), it executes a Vector Search.
  4. The Agent can feed the output of the Vector Search (e.g., a list of suspect IDs) into the `WHERE IN ()` clause of its next SQL query, enabling complex multi-step cross-referencing.

## 5. Performance & Scale Bottlenecks

### Bottleneck 1: Agent Reasoning Time
- **Problem:** LLMs writing SQL, getting an error, and rewriting it takes 10-20 seconds.
- **Solution:** Stream the intermediate reasoning steps to the frontend (like ChatGPT's "Thinking...") so the investigator sees progress. Implement semantic caching (Redis) so identical questions return instantly.

### Bottleneck 2: LLM Context Limits with Massive SQL Results
- **Problem:** If a query returns 50,000 rows, it crashes the LLM context window.
- **Solution:** Enforce `LIMIT 100` on the LLM's SQL execution wrapper. If the LLM needs to process more, force it to write an aggregate SQL query (`SUM()`, `GROUP BY`) instead of returning raw rows to its context.

## 6. Key Tradeoffs

- **Optimized For:** Accuracy, Auditability, and Reliability. By relying heavily on deterministic SQL generation and explicit UUID injection, we sacrifice some "conversational fluidity" for absolute mathematical correctness and zero-hallucination citations.
- **Sacrificed:** Speed of implementation and cloud costs. Running dedicated OLAP clusters and managed Vector DBs is expensive compared to local DuckDB/SQLite, but it is the only way to support concurrent investigators running heavy aggregations across millions of rows without locking the database.
