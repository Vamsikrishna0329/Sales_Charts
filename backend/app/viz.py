
from typing import List, Dict
import re
from .logging_config import get_logger

logger = get_logger(__name__)

def infer_viz_from_result(columns: List[str], rows: list) -> Dict:
    # Very simple heuristic: if two columns and first is categorical-like, use bar
    if len(columns) >= 2 and rows:
        x, y = columns[0], columns[1]
        # Check if this might be time series data
        if _is_date_column(x) and (isinstance(rows[0][1], (int, float)) or _is_numeric_str(rows[0][1])):
            return {"type": "line", "x": x, "y": y, "title": f"{y} over time"}
        elif isinstance(rows[0][1], (int, float)) or _is_numeric_str(rows[0][1]):
            return {"type": "bar", "x": x, "y": y, "title": f"{y} by {x}"}
        # Check if this might be good for a pie chart
        elif _is_good_for_pie_chart(columns, rows):
            return {"type": "pie", "x": x, "y": y, "title": f"{y} distribution"}
    # fallback
    return {"type": "table", "title": "Results"}

def _is_numeric_str(v):
    try:
        float(v)
        return True
    except Exception:
        return False

def _is_date_column(column_name: str) -> bool:
    """Check if a column name suggests it contains date/time data"""
    date_keywords = ['date', 'time', 'year', 'month', 'day']
    column_lower = column_name.lower()
    return any(keyword in column_lower for keyword in date_keywords)

def _is_good_for_pie_chart(columns: List[str], rows: list) -> bool:
    """Check if data is appropriate for a pie chart"""
    # Must have exactly 2 columns (category and value)
    if len(columns) != 2:
        return False
    
    # Check if we have a reasonable number of categories (not too many for a pie chart)
    if len(rows) > 10 or len(rows) < 2:
        return False
    
    # Check if the second column contains numeric data
    for row in rows:
        if not (isinstance(row[1], (int, float)) or _is_numeric_str(row[1])):
            return False
    
    # Check if all values are positive (needed for pie charts)
    for row in rows:
        value = float(row[1]) if _is_numeric_str(row[1]) else row[1]
        if value < 0:
            return False
    
    return True
