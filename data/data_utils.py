import os
import pandas as pd
import yfinance as yf

def get_historical_data(symbol: str, start_date: str, end_date: str, cache_dir: str = "data") -> pd.DataFrame:
    """
    Downloads historical price data for a symbol from Yahoo Finance and caches it.
    If cached file exists, it loads from the cache.
    
    Parameters:
    - symbol: Stock ticker symbol (e.g., 'AAPL')
    - start_date: Start date string (YYYY-MM-DD)
    - end_date: End date string (YYYY-MM-DD)
    - cache_dir: Directory to save the CSV cache
    
    Returns:
    - pandas.DataFrame with columns: open, high, low, close, volume, indexed by datetime
    """
    os.makedirs(cache_dir, exist_ok=True)
    cache_path = os.path.join(cache_dir, f"{symbol}_{start_date}_{end_date}.csv")
    
    if os.path.exists(cache_path):
        print(f"Loading data for {symbol} from cache: {cache_path}")
        df = pd.read_csv(cache_path, index_col=0, parse_dates=True)
        return df

    print(f"Downloading historical data for {symbol} from {start_date} to {end_date}...")
    try:
        # Download data
        df = yf.download(symbol, start=start_date, end=end_date)
        
        if df.empty:
            raise ValueError(f"No data returned for ticker {symbol} from yfinance.")
            
        # Handle MultiIndex columns if present (common in newer yfinance versions)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.droplevel(1)
            
        # Ensure column names are lowercase
        df.columns = [str(col).lower() for col in df.columns]
        
        # Verify required columns exist
        required_cols = ['open', 'high', 'low', 'close', 'volume']
        for col in required_cols:
            if col not in df.columns:
                raise ValueError(f"Missing required column '{col}' in downloaded data.")
                
        # Drop any columns that are not needed
        df = df[required_cols]
        
        # Save to cache
        df.to_csv(cache_path)
        print(f"Successfully downloaded and cached data to {cache_path}")
        return df
        
    except Exception as e:
        print(f"Error downloading data for {symbol}: {e}")
        raise
