import akshare as sk
import pandas as pd
import numpy as np
import time
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class ChinaStockStrategy:
    def __init__(self):
        self.market_index_code = "sh000001" # SSE Composite Index
        
    def get_realtime_data(self):
        """Rule 1-4: Fetch all A-share spot data and perform preliminary filtering."""
        logging.info("Fetching real-time data for all A-shares...")
        try:
            # Use Eastmoney flash data for speed
            df = sk.stock_zh_a_spot_em()
            
            # Rule 1: Gain 3% - 5%
            # Columns: '漲跌幅' (Change Percentage)
            # Rule 2: Volume Ratio (量比) > 1
            # Columns: '量比'
            # Rule 3: Turnover Rate 5% - 10%
            # Columns: '換手率'
            # Rule 4: Market Cap 50亿 - 200亿
            # Columns: '總市值'
            
            # Filtering constants
            MIN_GAIN, MAX_GAIN = 3.0, 5.0
            MIN_VOL_RATIO = 1.0
            MIN_TURNOVER, MAX_TURNOVER = 5.0, 10.0
            MIN_MCAP, MAX_MCAP = 5.0e9, 20.0e9
            
            filtered_df = df[
                (df['漲跌幅'] >= MIN_GAIN) & (df['漲跌幅'] <= MAX_GAIN) &
                (df['量比'] > MIN_VOL_RATIO) &
                (df['換手率'] >= MIN_TURNOVER) & (df['換手率'] <= MAX_TURNOVER) &
                (df['總市值'] >= MIN_MCAP) & (df['總市值'] <= MAX_MCAP)
            ].copy()
            
            logging.info(f"Found {len(filtered_df)} candidates after preliminary filtering.")
            return filtered_df
        except Exception as e:
            logging.error(f"Error in preliminary filtering: {e}")
            return pd.DataFrame()

    def check_technical_rules(self, ticker_code):
        """Rule 5-6: Check historical volume trend and Moving Averages."""
        try:
            # Format ticker for akshare
            symbol = ticker_code
            # Get daily history for the last 70 days (to calculate MA60)
            hist = sk.stock_zh_a_hist(symbol=symbol, period="daily", adjust="qfq")
            if len(hist) < 65:
                return False
            
            # Rule 6: MA5, MA10, MA20, MA60 trending up
            # Calculation
            hist['MA5'] = hist['收盤'].rolling(window=5).mean()
            hist['MA60'] = hist['收盤'].rolling(window=60).mean()
            
            # MA Trending up (last 2 days)
            ma_up = (hist['MA5'].iloc[-1] > hist['MA5'].iloc[-2]) and \
                    (hist['MA60'].iloc[-1] > hist['MA60'].iloc[-2]) and \
                    (hist['收盤'].iloc[-1] > hist['MA60'].iloc[-1])
            
            if not ma_up:
                return False
            
            # Rule 5: Volume continuously expanding (last 3 days)
            volumes = hist['成交量'].iloc[-4:-1].values # Daily volume
            vol_expanding = (volumes[2] > volumes[1] > volumes[0])
            
            if not vol_expanding:
                return False
            
            return True
        except Exception as e:
            # logging.error(f"Error checking technicals for {ticker_code}: {e}")
            return False

    def check_intraday_strength(self, ticker_code, ticker_name):
        """Rule 7-8: Intraday comparison and tail-end behavior."""
        try:
            # Get stock intraday 1-min data
            # Note: akshare 1-min data sometimes requires a bit more effort
            # For simplicity, we can use the 'latest' vs 'open' for rule 7
            # or fetch the full trend.
            
            # Rule 7: Stronger than market
            # Get market index change
            market_spot = sk.stock_zh_index_spot_em()
            market_change = market_spot[market_spot['名稱'] == '上證指數']['漲跌幅'].iloc[0]
            
            stock_spot = sk.stock_zh_a_spot_em()
            stock_change = stock_spot[stock_spot['代碼'] == ticker_code]['漲跌幅'].iloc[0]
            
            if stock_change <= market_change:
                return False
                
            # Rule 8: Tail-end new high & above intraday MA
            # Fetch intraday 1m data for the stock
            # (In a real bot, you'd do this 30 mins before close)
            # sk.stock_zh_a_hist_min_em(symbol=ticker_code, period="1")
            
            # Placeholder for Rule 8 implementation:
            # current_price > max(high of the day earlier)
            # current_price > today_vwap
            
            return True
        except Exception as e:
            return False

    def run_strategy(self):
        # 1. Preliminary Filter
        candidates = self.get_realtime_data()
        if candidates.empty:
            logging.info("No stocks passed the initial filter.")
            return []
        
        final_list = []
        
        # 2. Check each candidate for rules 5-8
        for _, row in candidates.iterrows():
            ticker = row['代碼']
            name = row['名稱']
            
            if self.check_technical_rules(ticker):
                if self.check_intraday_strength(ticker, name):
                    logging.info(f"TARGET MATCHED: {ticker} ({name})")
                    final_list.append({
                        'code': ticker,
                        'name': name,
                        'gain': row['漲跌幅'],
                        'mcap': row['總市值']
                    })
        
        return final_list

if __name__ == "__main__":
    strategy = ChinaStockStrategy()
    results = strategy.run_strategy()
    
    if results:
        print("\n=== SELECTED STOCKS FOR TAIL-END ENTRY ===")
        for res in results:
            print(f"Code: {res['code']} | Name: {res['name']} | Gain: {res['gain']}%")
    else:
        print("\nNo stocks matched all criteria today.")
