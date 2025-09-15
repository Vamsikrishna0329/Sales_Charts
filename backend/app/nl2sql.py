# backend/app/nl2sql.py
import os, json
from typing import Dict, Any
from dataclasses import dataclass
from langgraph.graph import StateGraph, START, END
from langchain_core.messages import HumanMessage, SystemMessage
from groq import Groq

from dotenv import load_dotenv
from pathlib import Path
from .logging_config import get_logger

logger = get_logger(__name__)

# --- .env loading (robust) ---
BACKEND_ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = BACKEND_ROOT / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=True)

GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

SYSTEM_INSTRUCTIONS = """
You translate natural language about the Northwind database into:
1) A single safe SQL SELECT query for the given schema.
2) A visualization spec for a chart.
3) A short 1-2 sentence summary.

Output STRICT JSON with keys: sql (string), viz (object), summary (string).
The viz object can be: { "type": "bar|line|pie|table", "x": "<col>", "y": "<col>", "title": "<title>" }.
Rules:
- Only SELECT queries. No DDL/DML.
- Use the provided schema snapshot (tables, columns, foreign keys).
- Prefer standard Northwind tables like Orders, Order_Details, Customers, Employees, Products, Categories, Suppliers.
- Use proper joins via the FK relations.
- Aggregate and group when appropriate.
- Return compact, executable SQL that runs on the target dialect.
- Use column aliases that are simple and chart-friendly (e.g., total_sales).
- If the user is asking for forecasting or predictions, include a time-based column (like OrderDate) and aggregate metrics.
- For category-based forecasting, GROUP BY both the time column and category column.
- For forecasting queries, do NOT filter by date ranges in the WHERE clause, as we need historical data for forecasting.
- For forecasting queries, include as much historical data as possible to improve the accuracy of the forecast.
- For category-based forecasting, always structure your SQL to return exactly three columns in this order:
  1. Date column (time-based)
  2. Category column (text-based)
  3. Value column (numeric, aggregated sales/quantity)
- Example: SELECT date_column, category_column, SUM(metric) AS value_column ...
- For Groq's llama3 model: Keep responses concise and focused. Output only valid JSON.
- If unsure, make a reasonable best guess and keep SQL valid.
"""

@dataclass
class State:
    user_query: str
    schema: Dict[str, Any]
    draft: Dict[str, Any] | None = None

# --- Helpers ---
def _require(key: str) -> str:
    v = os.getenv(key)
    if not v:
        raise RuntimeError(f"Missing required environment variable: {key}")
    return v

def _get_groq_client() -> Groq:
    logger.debug("=== Getting GROQ_API_KEY from environment ===")
    api_key = _require("GROQ_API_KEY")  # read at call time
    logger.debug(f"=== API Key length: {len(api_key) if api_key else 0} ===")
    logger.debug("=== Creating Groq client ===")
    client = Groq(api_key=api_key)
    logger.debug("=== Groq client created successfully ===")
    return client

def _build_prompt(user_query: str, schema: Dict[str, Any]) -> str:
    schema_str = json.dumps(schema.get("tables", {}), indent=2)[:12000]
    forecast_instruction = ""
    if schema.get("forecast_request"):
        # Check if this is a category-based forecast request
        category_forecast = "by category" in user_query.lower() or "per category" in user_query.lower()
        logger.debug(f"Category forecast detected: {category_forecast} for query: {user_query}")
        if category_forecast:
            forecast_instruction = "\nNOTE: This is a CATEGORY-BASED FORECASTING REQUEST. Please structure your SQL query to return time series data with a date column, category column, and numeric values for forecasting. GROUP BY both the time column and category column."
        else:
            forecast_instruction = "\nNOTE: This is a FORECASTING REQUEST. Please structure your SQL query to return time series data with a date column and numeric values for forecasting."
    
    return f"""
USER QUESTION:
{user_query}

SCHEMA SNAPSHOT (tables with columns and foreign keys):
{schema_str}
{forecast_instruction}

Return STRICT JSON with keys: sql, viz, summary.
SQL must be valid for the target database URL: {schema.get('driver')}
"""

# --- LLM call ---
def _llm_call(prompt: str) -> Dict[str, Any]:
    try:
        logger.debug("=== Creating Groq client ===")
        client = _get_groq_client()
        logger.debug("=== Groq client created successfully ===")
        logger.debug(f"=== Using model: {GROQ_MODEL} ===")
        resp = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_INSTRUCTIONS},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=800,
        )
        content = resp.choices[0].message.content
        logger.debug(f"=== Raw LLM response: {content} ===")
        try:
            # Handle Markdown code blocks
            if content.startswith("```json"):
                content = content[7:]  # Remove ```json
            if content.startswith("```"):
                content = content[3:]  # Remove ```
            if content.endswith("```"):
                content = content[:-3]  # Remove ```
            content = content.strip()
            parsed_content = json.loads(content)
            # Validate the required keys exist
            if 'sql' in parsed_content and 'viz' in parsed_content and 'summary' in parsed_content:
                return parsed_content
            else:
                # If required keys are missing, return default structure
                return {
                    "sql": parsed_content.get("sql", ""),
                    "viz": parsed_content.get("viz", {"type": "table", "title": "Results"}),
                    "summary": parsed_content.get("summary", "I could not parse the model output.")
                }
        except Exception as e:
            logger.error(f"Error parsing LLM response: {e}")
            return {
                "sql": "",
                "viz": {"type": "table", "title": "Results"},
                "summary": "I could not parse the Groq model output."
            }
    except Exception as e:
        logger.error(f"Error calling LLM: {e}")
        return {
            "sql": "",
            "viz": {"type": "table", "title": "API Error"},
            "summary": "There was an error connecting to the Groq service. Please try again later."
        }

# --- Graph nodes ---
def propose_sql(state: State) -> State:
    try:
        prompt = _build_prompt(state.user_query, state.schema)
        state.draft = _llm_call(prompt)
    except Exception as e:
        # Handle other exceptions
        logger.error(f"Error in propose_sql: {e}")
        state.draft = {
            "sql": "",
            "viz": {"type": "table", "title": "API Error"},
            "summary": "There was an error connecting to the Groq service. Please try again later."
        }
    return state

def validate_or_fix(state: State) -> State:
    d = state.draft or {}
    if not isinstance(d, dict):
        d = {}
    if "sql" not in d or not isinstance(d.get("sql"), str):
        d["sql"] = ""
    if "viz" not in d or not isinstance(d.get("viz"), dict):
        d["viz"] = {"type": "table", "title": "Results"}
    if "summary" not in d or not isinstance(d.get("summary"), str):
        d["summary"] = "Query results."
    state.draft = d
    return state

# --- Pipeline entry ---
def nl2sql_graph(user_query: str, schema: Dict[str, Any]) -> Dict[str, Any]:
    try:
        g = StateGraph(State)
        g.add_node("propose_sql", propose_sql)
        g.add_node("validate", validate_or_fix)
        g.add_edge(START, "propose_sql")
        g.add_edge("propose_sql", "validate")
        g.add_edge("validate", END)
        app = g.compile()
        
        result = app.invoke(State(user_query=user_query, schema=schema))
        
        # LangGraph may return a dict instead of the dataclass.
        if isinstance(result, dict):
            draft = result.get("draft")
        else:
            draft = getattr(result, "draft", None)
        
        return draft or {
            "sql": "",
            "viz": {"type": "table", "title": "Results"},
            "summary": ""
        }
    except Exception as e:
        # Handle other exceptions
        logger.error(f"Error in nl2sql_graph: {e}")
        return {
            "sql": "",
            "viz": {"type": "table", "title": "API Error"},
            "summary": "There was an error connecting to the Groq service. Please try again later."
        }
