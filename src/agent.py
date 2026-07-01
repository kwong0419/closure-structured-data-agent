import json
import os
from openai import OpenAI
from typing import List, Dict, Any
from .database import DatabaseEngine
from .citations import extract_and_format_citations

class StructuredDataAgent:
    def __init__(self, db_engine: DatabaseEngine):
        self.db = db_engine
        
        # Will fail if OPENAI_API_KEY is not in environment
        self.client = OpenAI()
        self.model = "gpt-4o"
        
        self.system_prompt = """
You are an advanced investigative AI agent for 'Closure', a law enforcement platform.
Your job is to answer the investigator's questions using the provided tools.

You have access to a DuckDB SQL database containing multiple tables (CSVs and Excel sheets).
You MUST provide exact row-level citations for every piece of data you use to formulate your answer.

IMPORTANT RULES:
1. First, always use `get_schema_info` to understand what tables and columns are available.
2. Use `execute_sql` for aggregations, filtering, joining, and temporal analysis.
3. Use `semantic_search` to find fuzzy matches in text columns (e.g., "transactions related to vehicles").
4. ALWAYS select the `row_id` column in your SQL queries.
5. In your final response to the user, you MUST inline the exact raw `row_id` values (e.g. [call_detail_records.xlsx__Outgoing__Row_14201]) directly after the claim you are making.
   Example: "The suspect called Marcus Williams 12 times [call_detail_records.xlsx__Outgoing__Row_123][call_detail_records.xlsx__Outgoing__Row_124]."
6. Do not try to format the "Sources" block yourself. The system will extract your inline raw brackets and format it for you. Just embed the brackets!
7. If a query fails, look at the error message, correct your SQL, and try again.
"""

        self.tools = [
            {
                "type": "function",
                "function": {
                    "name": "get_schema_info",
                    "description": "Get the database schema, including all table names, column names, types, and sample rows.",
                    "parameters": {
                        "type": "object",
                        "properties": {},
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "execute_sql",
                    "description": "Execute a DuckDB SQL query. ALWAYS select the row_id column so you can cite it.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "The SQL query to execute."
                            }
                        },
                        "required": ["query"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "semantic_search",
                    "description": "Search for rows semantically similar to the query.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "The natural language concept to search for (e.g. 'car purchase')."
                            },
                            "top_k": {
                                "type": "integer",
                                "description": "Number of results to return. Default 5."
                            }
                        },
                        "required": ["query"]
                    }
                }
            }
        ]

    def run_query(self, user_query: str) -> str:
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": user_query}
        ]
        
        while True:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=self.tools,
                tool_choice="auto",
                temperature=0.0
            )
            
            message = response.choices[0].message
            messages.append(message)
            
            # If no tool calls, the model has synthesized the final answer
            if not message.tool_calls:
                # Format the citations before returning
                return extract_and_format_citations(message.content)
                
            # Handle tool calls
            for tool_call in message.tool_calls:
                function_name = tool_call.function.name
                args = json.loads(tool_call.function.arguments)
                
                tool_result = ""
                
                try:
                    if function_name == "get_schema_info":
                        tool_result = self.db.get_schema_info()
                    elif function_name == "execute_sql":
                        print(f"Agent executing SQL:\n{args['query']}")
                        df = self.db.execute_sql(args['query'])
                        # Convert to string representation (truncate if too massive, but hopefully LLM uses LIMIT or aggregates)
                        if len(df) > 100:
                            tool_result = df.head(100).to_string() + "\n... (truncated to 100 rows)"
                        else:
                            tool_result = df.to_string()
                    elif function_name == "semantic_search":
                        print(f"Agent executing Semantic Search: '{args['query']}'")
                        results = self.db.semantic_search(args['query'], args.get('top_k', 5))
                        tool_result = json.dumps(results, indent=2)
                    else:
                        tool_result = f"Error: Unknown function {function_name}"
                except Exception as e:
                    tool_result = f"Error executing tool: {str(e)}"
                    
                # Append tool result to messages
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": function_name,
                    "content": tool_result
                })
