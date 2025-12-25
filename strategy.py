import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class ClosingBellStrategy:
    def __init__(self, tickers, benchmark_ticker="^GSPC"):
        """
        :param tickers: List of tickers to scan
        :param benchmark_ticker: Benchmark index (e.g., ^GSPC for S&P 500, 000001.SS for SSE)
        """
        self.tickers = tickers
        self.benchmark_ticker = benchmark_ticker
        self.results = []

    def get_data(self, ticker):
        try:
            stock = yf.Ticker(ticker)
            # Fetch daily data for historical indicators (6 months should be enough for 60D MA)
            hist_daily = stock.history(period="6mo")
            # Fetch intraday data (1m interval for the last day)
            hist_intraday = stock.history(period="1d", interval="1m")
            info = stock.info
            return hist_daily, hist_intraday, info
        except Exception as e:
            logging.error(f"Error fetching data for {ticker}: {e}")
            return None, None, None

    def filter_rules(self, ticker):
        daily, intraday, info = self.get_data(ticker)
        if daily is None or intraday.empty or daily.empty:
            return None

        # Rule 1: Gain between 3% and 5%
        # Using today's close vs yesterday's close
        current_price = intraday['Close'].iloc[-1]
        prev_close = daily['Close'].iloc[-2]
        gain = (current_price - prev_close) / prev_close
        if not (0.03 <= gain <= 0.05):
            return None

        # Rule 2: Volume Ratio (量比) > 1
        # Simplified: (Today's avg vol per min) / (Last 5 days avg vol per min)
        avg_vol_5d = daily['Volume'].iloc[-6:-1].mean()
        # total minutes today (approx 390 for US, 240 for China)
        # Let's assume US market for generic logic, or adjust based on market
        minutes_passed = len(intraday) 
        if minutes_passed == 0: return None
        current_vol_rate = intraday['Volume'].sum() / minutes_passed
        # Assuming 390 trading minutes for US
        avg_vol_rate_5d = avg_vol_5d / 390 
        volume_ratio = current_vol_rate / avg_vol_rate_5d
        if volume_ratio < 1:
            return None

        # Rule 3: Turnover Rate between 5% and 10%
        # Turnover = Day Volume / Float Shares
        float_shares = info.get('floatShares')
        if not float_shares:
            return None
        turnover_rate = intraday['Volume'].sum() / float_shares
        if not (0.05 <= turnover_rate <= 0.10):
            return None

        # Rule 4: Market Cap between 5B and 20B
        market_cap = info.get('marketCap', 0)
        # Assuming units are consistent with strategy (e.g., 5B to 20B)
        if not (5e9 <= market_cap <= 20e9):
            return None

        # Rule 5: Volume continuously expanding (last 3 days)
        # Checking daily volume trend
        recent_volumes = daily['Volume'].iloc[-4:-1] # excludes today's partial
        if not (recent_volumes.iloc[2] > recent_volumes.iloc[1] > recent_volumes.iloc[0]):
            return None

        # Rule 6: Short-term MA and MA60 trending up
        # MA5, MA10, MA60
        daily['MA5'] = daily['Close'].rolling(window=5).mean()
        daily['MA10'] = daily['Close'].rolling(window=10).mean()
        daily['MA60'] = daily['Close'].rolling(window=60).mean()
        
        # Check if MA5 > MA10 and both are trending up, and price > MA60 which is trending up
        is_trending_up = (
            daily['MA5'].iloc[-1] > daily['MA5'].iloc[-2] and
            daily['MA60'].iloc[-1] > daily['MA60'].iloc[-2] and
            current_price > daily['MA60'].iloc[-1]
        )
        if not is_trending_up:
            return None

        # Rule 7: Stronger than market (intraday)
        benchmark = yf.Ticker(self.benchmark_ticker).history(period="1d", interval="1m")
        if not benchmark.empty:
            bench_start = benchmark['Close'].iloc[0]
            bench_current = benchmark['Close'].iloc[-1]
            bench_return = (bench_current - bench_start) / bench_start
            
            stock_start = intraday['Close'].iloc[0]
            stock_return = (current_price - stock_start) / stock_start
            if stock_return <= bench_return:
                return None

        # Rule 8: Tail end new high (尾盤創新高)
        # Check if current price is highest in the last 30 minutes
        last_30m_high = intraday['High'].iloc[-30:].max()
        if current_price < last_30m_high:
            return None
        
        # Rule 8 side condition: Not breaking below intraday MA (均線)
        # Intraday MA is often defined as Volume Weighted Average Price (VWAP)
        intraday['Cum_Vol'] = intraday['Volume'].cumsum()
        intraday['Cum_Val'] = (intraday['Close'] * intraday['Volume']).cumsum()
        vwap = intraday['Cum_Val'] / intraday['Cum_Vol']
        if current_price < vwap.iloc[-1]:
            return None

        return {
            'ticker': ticker,
            'gain': gain,
            'vol_ratio': volume_ratio,
            'turnover': turnover_rate,
            'market_cap': market_cap
        }

    def run(self):
        logging.info(f"Starting scan for {len(self.tickers)} tickers...")
        for ticker in self.tickers:
            logging.info(f"Checking {ticker}...")
            res = self.filter_rules(ticker)
            if res:
                logging.info(f"MATCH FOUND: {ticker}")
                self.results.append(res)
        return self.results

if __name__ == "__main__":
    # Example tickers (mix of US stocks or could be used for A-shares like 600519.SS)
    # Since yfinance is slow for thousands of stocks, you'd typically start with a narrowed list
    # or use a multi-threaded approach.
    candidates = ["AAPL", "TSLA", "NVDA", "AMD", "MSFT"] # Replacement for actual gainers list
    
    strategy = ClosingBellStrategy(candidates)
    matches = strategy.run()
    
    print("\n--- Final Candidates ---")
    for m in matches:
        print(m)
