import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import PolynomialFeatures
from typing import List, Dict, Any, Tuple
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from .logging_config import get_logger

logger = get_logger(__name__)

def prepare_time_series_data(rows: List[Tuple], columns: List[str], date_column: str, value_column: str) -> pd.DataFrame:
    """
    Prepare time series data from raw database results.
    
    Args:
        rows: List of tuples from database query
        columns: List of column names
        date_column: Name of the date column
        value_column: Name of the value column to forecast
        
    Returns:
        DataFrame with date and value columns
    """
    logger.debug(f"Preparing time series data with rows: {rows}")
    logger.debug(f"Columns: {columns}")
    logger.debug(f"Date column: {date_column}, Value column: {value_column}")
    
    # Create DataFrame from rows and columns
    df = pd.DataFrame(rows, columns=columns)
    logger.debug(f"DataFrame created: {df.head()}")
    
    # Convert date column to datetime
    try:
        df[date_column] = pd.to_datetime(df[date_column])
        logger.debug(f"Date column converted to datetime: {df[date_column].head()}")
    except Exception as e:
        logger.error(f"Error converting date column to datetime: {e}")
        raise ValueError(f"Could not convert date column '{date_column}' to datetime format")
    
    # Check if there's a category column (assuming it's the second column if it exists)
    category_column = columns[1] if len(columns) > 2 else None
    
    if category_column:
        try:
            logger.debug(f"Creating subset with date_column: {date_column}, category_column: {category_column}, value_column: {value_column}")
            logger.debug(f"df[{date_column}]: {df[date_column]}")
            logger.debug(f"df[{category_column}]: {df[category_column]}")
            logger.debug(f"df[{value_column}]: {df[value_column]}")
            # Create a new dataframe with only the needed columns
            df_subset = pd.DataFrame({
                'date': df[date_column],
                'category': df[category_column],
                'value': df[value_column]
            })
            logger.debug(f"DataFrame subset: {df_subset.head()}")
            # Group by date and category and sum values
            df_grouped = df_subset.groupby(['date', 'category'], as_index=False)['value'].sum()
            logger.debug(f"Category-based grouping successful: {df_grouped.head()}")
        except Exception as e:
            logger.error(f"Error grouping by date and category: {e}")
            import traceback
            traceback.print_exc()
            # Fallback to grouping by date only
            df_grouped = df.groupby(date_column, as_index=False)[value_column].sum()
            df_grouped = df_grouped.rename(columns={date_column: 'date', value_column: 'value'})
    else:
        try:
            # Create a new dataframe with only the needed columns
            df_subset = pd.DataFrame({
                'date': df[date_column],
                'value': df[value_column]
            })
            # Group by date and sum values (for aggregation)
            df_grouped = df_subset.groupby('date', as_index=False)['value'].sum()
        except Exception as e:
            logger.error(f"Error grouping by date: {e}")
            raise ValueError(f"Could not group data by date column '{date_column}'")
    
    # Sort by date
    df_grouped = df_grouped.sort_values('date').reset_index(drop=True)
    
    return df_grouped

def forecast_linear_trend(df: pd.DataFrame, periods: int = 12) -> Dict[str, Any]:
    """
    Perform linear trend forecasting.
    
    Args:
        df: DataFrame with 'date' and 'value' columns (and optionally 'category')
        periods: Number of periods to forecast
        
    Returns:
        Dictionary with forecast results
    """
    # Check if this is category-based data
    has_category = 'category' in df.columns
    
    if has_category:
        # Handle category-based forecasting
        categories = df['category'].unique()
        historical_data = []
        forecast_data = []
        
        # Prepare data for linear regression
        df = df.copy()
        try:
            df['date_ordinal'] = df['date'].apply(lambda x: x.toordinal())
        except Exception as e:
            logger.error(f"Error converting dates to ordinals: {e}")
            raise ValueError("Could not convert dates to numerical format for regression")
        
        for category in categories:
            # Filter data for this category
            cat_df = df[df['category'] == category]
            
            if len(cat_df) < 2:
                # Not enough data for this category, skip it
                continue
            
            try:
                # Ensure the value column contains numeric data
                y = pd.to_numeric(cat_df['value'], errors='raise').values
                # Update X to use the validated y values
                X = cat_df[['date_ordinal']].values
                
                model = LinearRegression()
                model.fit(X, y)
            except Exception as e:
                logger.error(f"Error training model for category {category}: {e}")
                continue
            
            # Generate future dates
            last_date = cat_df['date'].max()
            future_dates = []
            for i in range(1, periods + 1):
                future_date = last_date + relativedelta(months=i)
                future_dates.append(future_date)
            
            # Prepare future data for prediction
            future_ordinals = np.array([d.toordinal() for d in future_dates]).reshape(-1, 1)
            
            # Make predictions
            future_values = model.predict(future_ordinals)
            
            # Combine historical and forecast data for this category
            cat_historical_data = [{'date': str(row['date']), 'category': category, 'value': row['value'], 'type': 'historical'}
                                  for _, row in cat_df.iterrows()]
            
            cat_forecast_data = [{'date': str(date), 'category': category, 'value': float(value), 'type': 'forecast'}
                                 for date, value in zip(future_dates, future_values)]
            
            historical_data.extend(cat_historical_data)
            forecast_data.extend(cat_forecast_data)
        
        return {
            'historical': historical_data,
            'forecast': forecast_data,
            'model': 'linear_trend',
            'trend': None  # For category-based data, trend is per category
        }
    else:
        # Handle regular forecasting
        # Prepare data for linear regression
        df = df.copy()
        try:
            df['date_ordinal'] = df['date'].apply(lambda x: x.toordinal())
        except Exception as e:
            logger.error(f"Error converting dates to ordinals: {e}")
            raise ValueError("Could not convert dates to numerical format for regression")
        
        try:
            # Ensure the value column contains numeric data
            y = pd.to_numeric(df['value'], errors='raise').values
            # Update X to use the validated y values
            X = df[['date_ordinal']].values
            
            model = LinearRegression()
            model.fit(X, y)
        except Exception as e:
            logger.error(f"Error training model: {e}")
            raise ValueError("Could not train the linear regression model")
        
        # Generate future dates
        last_date = df['date'].max()
        future_dates = []
        for i in range(1, periods + 1):
            future_date = last_date + relativedelta(months=i)
            future_dates.append(future_date)
        
        # Prepare future data for prediction
        future_ordinals = np.array([d.toordinal() for d in future_dates]).reshape(-1, 1)
        
        # Make predictions
        future_values = model.predict(future_ordinals)
        
        # Combine historical and forecast data
        historical_data = [{'date': str(row['date']), 'value': row['value'], 'type': 'historical'}
                          for _, row in df.iterrows()]
        
        forecast_data = [{'date': str(date), 'value': float(value), 'type': 'forecast'}
                         for date, value in zip(future_dates, future_values)]
        
        return {
            'historical': historical_data,
            'forecast': forecast_data,
            'model': 'linear_trend',
            'trend': 'increasing' if model.coef_[0] > 0 else 'decreasing' if model.coef_[0] < 0 else 'stable'
        }

def forecast_moving_average(df: pd.DataFrame, periods: int = 12, window: int = 3) -> Dict[str, Any]:
    """
    Perform moving average forecasting.
    
    Args:
        df: DataFrame with 'date' and 'value' columns (and optionally 'category')
        periods: Number of periods to forecast
        window: Moving average window size
        
    Returns:
        Dictionary with forecast results
    """
    # Check if this is category-based data
    has_category = 'category' in df.columns
    
    if has_category:
        # Handle category-based forecasting
        categories = df['category'].unique()
        historical_data = []
        forecast_data = []
        
        # Calculate moving average for each category
        df = df.copy()
        try:
            # Ensure the value column contains numeric data
            df['value'] = pd.to_numeric(df['value'], errors='raise')
            df['moving_avg'] = df.groupby('category')['value'].rolling(window=window).mean().reset_index(level=0, drop=True)
        except Exception as e:
            logger.error(f"Error calculating moving average for category data: {e}")
            # Fallback to simple moving average
            df['moving_avg'] = df['value'].rolling(window=window).mean()
        
        for category in categories:
            # Filter data for this category
            cat_df = df[df['category'] == category]
            
            if len(cat_df) < window:
                # Not enough data for this category, skip it
                continue
            
            
            # Use the last moving average value for future predictions
            try:
                last_ma = cat_df['moving_avg'].dropna().iloc[-1]
            except IndexError:
                # Not enough data points for moving average, skip this category
                continue
            # Generate future dates
            last_date = cat_df['date'].max()
            future_dates = []
            for i in range(1, periods + 1):
                future_date = last_date + relativedelta(months=i)
                future_dates.append(future_date)
            
            # Create forecast data (constant value) for this category
            cat_historical_data = [{'date': str(row['date']), 'category': category, 'value': row['value'], 'type': 'historical'}
                                  for _, row in cat_df.iterrows()]
            
            cat_forecast_data = [{'date': str(date), 'category': category, 'value': float(last_ma), 'type': 'forecast'}
                                 for date in future_dates]
            
            historical_data.extend(cat_historical_data)
            forecast_data.extend(cat_forecast_data)
        
        return {
            'historical': historical_data,
            'forecast': forecast_data,
            'model': 'moving_average',
            'window': window
        }
    else:
        # Handle regular forecasting
        # Calculate moving average
        df = df.copy()
        try:
            # Ensure the value column contains numeric data
            df['value'] = pd.to_numeric(df['value'], errors='raise')
            df['moving_avg'] = df['value'].rolling(window=window).mean()
        except Exception as e:
            logger.error(f"Error calculating moving average: {e}")
            raise ValueError("Could not calculate moving average due to non-numeric data")
        
        # Use the last moving average value for future predictions
        try:
            last_ma = df['moving_avg'].dropna().iloc[-1]
        except IndexError:
            # Not enough data points for moving average
            raise ValueError("Not enough data points to calculate moving average")
        
        # Generate future dates
        last_date = df['date'].max()
        future_dates = []
        for i in range(1, periods + 1):
            future_date = last_date + relativedelta(months=i)
            future_dates.append(future_date)
        
        # Create forecast data (constant value)
        historical_data = [{'date': str(row['date']), 'value': row['value'], 'type': 'historical'}
                          for _, row in df.iterrows()]
        
        forecast_data = [{'date': str(date), 'value': float(last_ma), 'type': 'forecast'}
                         for date in future_dates]
        
        return {
            'historical': historical_data,
            'forecast': forecast_data,
            'model': 'moving_average',
            'window': window
        }

def detect_forecast_request(user_query: str) -> bool:
    """
    Detect if the user query is asking for a forecast.
    
    Args:
        user_query: Natural language query from user
        
    Returns:
        True if forecast is requested, False otherwise
    """
    forecast_keywords = [
        'forecast', 'predict', 'future', 'trend', 'projection',
        'next year', 'next month', 'next quarter', 'next', 'upcoming'
    ]
    
    query_lower = user_query.lower()
    return any(keyword in query_lower for keyword in forecast_keywords)

def generate_forecast_sql(original_sql: str, date_column: str) -> str:
    """
    Generate SQL query for time series data extraction.
    
    Args:
        original_sql: Original SQL query
        date_column: Name of the date column
        
    Returns:
        Modified SQL query for time series data
    """
    # This is a simplified approach - in practice, you might want to parse and modify the SQL more carefully
    return original_sql

def format_forecast_results(forecast_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Format forecast results for display.
    
    Args:
        forecast_result: Raw forecast results
        
    Returns:
        Formatted results for frontend display
    """
    try:
        all_data = forecast_result['historical'] + forecast_result['forecast']
        
        # Check if this is category-based data
        has_category = 'category' in all_data[0] if all_data else False
        
        if has_category:
            # Return data in the format expected by the frontend for category-based data
            # Each row should be [date, category, value, type]
            rows = []
            for item in all_data:
                rows.append([item['date'], item['category'], item['value'], item['type']])
            
            return {
                'columns': ['date', 'category', 'value', 'type'],
                'rows': rows,
                'forecast_metadata': {
                    'model': forecast_result.get('model', 'unknown'),
                    'trend': forecast_result.get('trend', None),
                    'window': forecast_result.get('window', None)
                }
            }
        else:
            # Return data in the format expected by the frontend
            # Each row should be [date, value, type]
            rows = []
            for item in all_data:
                rows.append([item['date'], item['value'], item['type']])
            
            return {
                'columns': ['date', 'value', 'type'],
                'rows': rows,
                'forecast_metadata': {
                    'model': forecast_result.get('model', 'unknown'),
                    'trend': forecast_result.get('trend', None),
                    'window': forecast_result.get('window', None)
                }
            }
    except Exception as e:
        logger.error(f"Error formatting forecast results: {e}")
        # Return empty results instead of crashing
        return {
            'columns': ['date', 'value', 'type'],
            'rows': [],
            'forecast_metadata': {
                'model': 'unknown',
                'trend': None,
                'window': None
            }
        }