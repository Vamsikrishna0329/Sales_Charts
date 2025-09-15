
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from .nl2sql import nl2sql_graph
from .db import DB, rows_to_dicts, get_schema_snapshot
from .sql_safety import ensure_safe_sql
from .viz import infer_viz_from_result
from .forecasting import detect_forecast_request, prepare_time_series_data, forecast_linear_trend, format_forecast_results
from .logging_config import setup_logging, get_logger
from dotenv import load_dotenv
from pathlib import Path
import os

# Set up logging
setup_logging()
logger = get_logger(__name__)

load_dotenv(dotenv_path=Path(__file__).resolve().parents[1] / ".env", override=True)
logger.debug("=== Environment Variables Debug ===")
logger.debug(f"GROQ_API_KEY exists: {bool(os.getenv('GROQ_API_KEY'))}")
logger.debug(f"GROQ_API_KEY length: {len(os.getenv('GROQ_API_KEY', ''))}")
logger.debug(f"GROQ_MODEL: {os.getenv('GROQ_MODEL')}")
logger.debug("===================================")
import re

app = FastAPI(title="Northwind Sales Insights API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    message: str

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/schema")
def schema():
    return get_schema_snapshot()

def extract_time_period(query: str) -> int:
    """
    Extract the time period (in months) from the user query.
    
    Args:
        query: User's natural language query
        
    Returns:
        Number of months to forecast
    """
    query_lower = query.lower()
    
    # Check for specific time periods
    if "next 3 months" in query_lower or "next three months" in query_lower:
        return 3
    elif "next 6 months" in query_lower or "next six months" in query_lower:
        return 6
    elif "next year" in query_lower or "next 12 months" in query_lower:
        return 12
    elif "next month" in query_lower:
        return 1
    elif "next quarter" in query_lower:
        return 3
    
    # Default to 12 months
    return 12

@app.post("/chat")
def chat(req: ChatRequest):
    try:
        logger.info("=== Starting chat endpoint ===")
        if not req.message or not req.message.strip():
            raise HTTPException(400, "Empty message")
        
        logger.info(f"Received message: {req.message}")
        
        # Build schema snapshot for the LLM prompt
        schema = get_schema_snapshot()
        logger.info("Schema loaded successfully")
        
        # Check if this is a forecasting request
        is_forecast = detect_forecast_request(req.message)
        logger.info(f"Forecast request detected: {is_forecast} for message: {req.message}")
        
        # Add debug prints for category-based forecasting
        if is_forecast:
            category_forecast = "by category" in req.message.lower() or "per category" in req.message.lower()
            logger.debug(f"Category forecast detected in main: {category_forecast} for message: {req.message}")
        
        # If this is a forecast request, modify the query to get time series data
        if is_forecast:
            # Add instructions to the system prompt to generate time series SQL
            schema["forecast_request"] = True
        
        # Run LangGraph pipeline (Groq LLM) to get SQL + viz suggestion + summary
        logger.info("Calling nl2sql_graph...")
        draft = nl2sql_graph(user_query=req.message, schema=schema)
        logger.debug(f"nl2sql_graph result: {draft}")
        sql = draft.get("sql", "").strip()
        viz = draft.get("viz", {})
        summary = draft.get("summary", "")
        
        logger.debug(f"SQL: {sql}")
        logger.debug(f"Viz: {viz}")

        # Handle rate limit or API errors
        if not sql and viz.get("title") in ["Rate Limit Exceeded", "API Error"]:
            # Return the error response directly instead of throwing 500
            return {
                "sql": sql,
                "rows": [],
                "columns": [],
                "viz": viz,
                "summary": summary or "There was an issue with the AI service. Please try again later.",
            }
        
        if not sql:
            raise HTTPException(500, "LLM failed to produce SQL")

        ensure_safe_sql(sql, schema)

        rows, columns = DB.run_sql(sql)
        logger.debug(f"Rows: {rows}")
        logger.debug(f"Columns: {columns}")
        logger.debug(f"Number of rows: {len(rows)}")
        
        logger.debug(f"Is forecast: {is_forecast}, Rows length: {len(rows)}")
        
        # Handle rate limit or API errors
        if not sql or viz.get("title") in ["Rate Limit Exceeded", "API Error"]:
            # Return the error response directly instead of throwing 500
            return {
                "sql": sql,
                "rows": rows,
                "columns": columns,
                "viz": viz,
                "summary": summary or "There was an issue with the AI service. Please try again later.",
            }
        
        # Handle forecasting requests
        if is_forecast and len(rows) > 0:
            try:
                logger.info("Processing forecast request")
                logger.debug(f"Rows for forecasting: {rows}")
                logger.debug(f"Columns for forecasting: {columns}")
                # For forecasting, we need a date column and a numeric column
                # Check if this is category-based data (3+ columns: date, category, value)
                if len(columns) >= 3:
                    date_column = columns[0]
                    category_column = columns[1]
                    value_column = columns[2]  # Use the third column (total_sales) as value
                    logger.debug(f"Category-based forecasting detected: date={date_column}, category={category_column}, value={value_column}")
                else:
                    # For regular forecasting (2 columns: date, value)
                    date_column = columns[0] if len(columns) > 0 else None
                    value_column = columns[1] if len(columns) > 1 else None
                    logger.debug(f"Regular forecasting detected: date={date_column}, value={value_column}")
                
                logger.debug(f"Date column: {date_column}, Value column: {value_column}")
                
                if date_column and value_column:
                    # Extract time period from query
                    forecast_periods = extract_time_period(req.message)
                    logger.debug(f"Forecast periods: {forecast_periods}")
                    
                    # Check if this is category-based data (3+ columns)
                    category_column = columns[2] if len(columns) > 2 else None
                    
                    # Prepare time series data
                    ts_data = prepare_time_series_data(rows, columns, date_column, value_column)
                    logger.debug(f"Time series data: {ts_data}")
                    
                    # Perform forecasting
                    forecast_result = forecast_linear_trend(ts_data, periods=forecast_periods)
                    logger.debug(f"Forecast result: {forecast_result}")
                    
                    # Format results for frontend
                    formatted_result = format_forecast_results(forecast_result)
                    logger.debug(f"Formatted result: {formatted_result}")
                    
                    # Update visualization for forecasting
                    if not viz or viz.get("type") == "table":
                        viz = {
                            "type": "line",
                            "x": "date",
                            "y": "value",
                            "title": "Forecast Results"
                        }
                    
                    return {
                        "sql": sql,
                        "rows": formatted_result["rows"],
                        "columns": formatted_result["columns"],
                        "viz": viz,
                        "summary": summary or "Here's the forecast results.",
                        "forecast_metadata": formatted_result["forecast_metadata"],
                        "is_forecast": True
                    }
                else:
                    logger.warning("Could not identify date and value columns for forecasting")
            except Exception as e:
                logger.error(f"Forecasting error: {e}")
                import traceback
                logger.error(traceback.format_exc())
                # If forecasting fails, fall back to regular query
        
        # If model didn't propose a viz, infer a simple one
        if not viz:
            viz = infer_viz_from_result(columns, rows)

        return {
            "sql": sql,
            "rows": rows,
            "columns": columns,
            "viz": viz,
            "summary": summary or "Here's what I found from your query.",
        }
    except Exception as e:
        logger.error(f"Error in chat endpoint: {e}")
        import traceback
        logger.error(traceback.format_exc())
        # Raise an HTTPException instead of returning a result
        raise HTTPException(status_code=500, detail="There was an error processing your request. Please try again later.")

