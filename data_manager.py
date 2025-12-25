import sqlite3
import pandas as pd
import yfinance as yf
import akshare as sk
import logging
from datetime import datetime, timedelta
import time
import os

# Configure robust logging
LOG_FILE = "stock_data_manager.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)

class DataManager:
    def __init__(self, db_path="stocks.db"):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # Tickers Table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS tickers (
                    symbol TEXT PRIMARY KEY,
                    exchange TEXT,
                    market TEXT,
                    last_sync_date TEXT,
                    is_active INTEGER DEFAULT 1,
                    manual_intervention INTEGER DEFAULT 0
                )
            ''')
            # Price Data Table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS price_data (
                    symbol TEXT,
                    date TEXT,
                    open REAL,
                    high REAL,
                    low REAL,
                    close REAL,
                    adj_close REAL,
                    volume INTEGER,
                    PRIMARY KEY (symbol, date)
                )
            ''')
            # Sync Logs Table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS sync_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    symbol TEXT,
                    status TEXT,
                    reason TEXT,
                    message TEXT
                )
            ''')
            conn.commit()

    def log_sync(self, symbol, status, reason, message=""):
        with self._get_connection() as conn:
            conn.execute('''
                INSERT INTO sync_logs (timestamp, symbol, status, reason, message)
                VALUES (?, ?, ?, ?, ?)
            ''', (datetime.now().isoformat(), symbol, status, reason, message))

    def add_tickers(self, symbols, market="US", exchange=""):
        with self._get_connection() as conn:
            for symbol in symbols:
                conn.execute('''
                    INSERT OR IGNORE INTO tickers (symbol, market, exchange)
                    VALUES (?, ?, ?)
                ''', (symbol, market, exchange))
            conn.commit()

    def get_pending_tickers(self):
        with self._get_connection() as conn:
            df = pd.read_sql_query("SELECT symbol, market, last_sync_date FROM tickers WHERE is_active = 1", conn)
            return df

    def sync_ticker(self, symbol, market="US", force_full=False):
        """Syncs a single ticker. Handles splits by refetching history if needed."""
        try:
            logging.info(f"Syncing {symbol}...")
            
            # 1. Determine start date
            with self._get_connection() as conn:
                res = conn.execute("SELECT last_sync_date FROM tickers WHERE symbol = ?", (symbol,)).fetchone()
                last_sync = res[0] if res else None

            if force_full or not last_sync:
                start_date = "1900-01-01"
                reason = "initial_load"
            else:
                # Go back a few days to catch any adjustments or missed data
                start_date = (datetime.strptime(last_sync, "%Y-%m-%d") - timedelta(days=7)).strftime("%Y-%m-%d")
                reason = "incremental_update"

            # 2. Fetch data (handling US and China)
            if market == "US":
                ticker_obj = yf.Ticker(symbol)
                # auto_adjust=False to get both Close and Adj Close (important for split detection)
                df = ticker_obj.history(start=start_date, auto_adjust=False)
                
                if df.empty:
                    self.log_sync(symbol, "SUCCESS", reason, "No new data found")
                    return

                # Check for splits in the fetched period
                if not force_full and not ticker_obj.splits[ticker_obj.splits.index >= start_date].empty:
                    logging.warning(f"Split detected for {symbol}. Triggering full history resync.")
                    self.log_sync(symbol, "RE-SYNC", "split_detected", "Refetching all history due to split")
                    return self.sync_ticker(symbol, market, force_full=True)

            elif market == "CN":
                # For China A-shares using akshare
                df = sk.stock_zh_a_hist(symbol=symbol, period="daily", start_date=start_date.replace("-", ""), adjust="qfq")
                if df.empty:
                    self.log_sync(symbol, "SUCCESS", reason, "No new data found")
                    return
                # Rename columns to match schema
                df = df.rename(columns={
                    '日期': 'Date', '開盤': 'Open', '最高': 'High', 
                    '最低': 'Low', '收盤': 'Close', '成交量': 'Volume'
                })
                df['adj_close'] = df['Close'] # akshare qfq is already adjusted
                df.set_index('Date', inplace=True)
                df.index = pd.to_datetime(df.index)

            # 3. Save to DB
            with self._get_connection() as conn:
                for idx, row in df.iterrows():
                    date_str = idx.strftime("%Y-%m-%d")
                    conn.execute('''
                        INSERT OR REPLACE INTO price_data 
                        (symbol, date, open, high, low, close, adj_close, volume)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (symbol, date_str, row['Open'], row['High'], row['Low'], row['Close'], row.get('Adj Close', row['Close']), row['Volume']))
                
                # Update last sync date
                last_date = df.index.max().strftime("%Y-%m-%d")
                conn.execute("UPDATE tickers SET last_sync_date = ? WHERE symbol = ?", (last_date, symbol))
                conn.commit()

            self.log_sync(symbol, "SUCCESS", reason, f"Updated up to {last_date}")
            logging.info(f"Successfully synced {symbol}")

        except Exception as e:
            logging.error(f"Failed to sync {symbol}: {e}")
            self.log_sync(symbol, "FAILED", "error", str(e))

    def set_manual_flag(self, symbol, status=1):
        with self._get_connection() as conn:
            conn.execute("UPDATE tickers SET manual_intervention = ? WHERE symbol = ?", (status, symbol))
            conn.commit()
            logging.warning(f"MANUAL FLAG set for {symbol}. System will pause sync for this ticker.")

    def run_batch_sync(self, batch_size=10):
        """Processes tickers in chunks. Non-blocking and resumable."""
        with self._get_connection() as conn:
            pending = pd.read_sql_query("""
                SELECT symbol, market, last_sync_date 
                FROM tickers 
                WHERE is_active = 1 AND manual_intervention = 0
            """, conn)
            
            flagged = pd.read_sql_query("""
                SELECT symbol FROM tickers WHERE manual_intervention = 1
            """, conn)
            
            if not flagged.empty:
                logging.warning(f"NOTIFICATION: {len(flagged)} tickers require manual intervention: {flagged['symbol'].tolist()}")

        if pending.empty:
            logging.info("Everything is up to date.")
            return

        logging.info(f"Starting batch sync for {len(pending)} tickers...")
        
        # Sort by last_sync_date (None first) to prioritize new/old data
        pending['last_sync_date'] = pending['last_sync_date'].fillna("0000-00-00")
        pending = pending.sort_values('last_sync_date')

        for i in range(0, len(pending), batch_size):
            chunk = pending.iloc[i : i + batch_size]
            logging.info(f"Processing chunk {i//batch_size + 1} ({len(chunk)} tickers)...")
            
            for _, row in chunk.iterrows():
                self.sync_ticker(row['symbol'], market=row['market'])
                # Politeness delay
                time.sleep(0.5)

if __name__ == "__main__":
    manager = DataManager()
    
    # 1. Add some initial tickers if empty
    with manager._get_connection() as conn:
        count = conn.execute("SELECT count(*) FROM tickers").fetchone()[0]
        if count == 0:
            logging.info("Initializing ticker list...")
            # Example mix
            manager.add_tickers(["AAPL", "TSLA", "MSFT", "NVDA"], market="US")
            manager.add_tickers(["600519", "000001", "000858"], market="CN")

    # 2. Run the update
    # Note: In a real scheduled job, you might run this without batch limits
    # but the run_batch_sync method itself is resumable because it checks DB state.
    manager.run_batch_sync(batch_size=5)
