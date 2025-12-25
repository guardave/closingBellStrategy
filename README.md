# 🔔 Closing Bell Strategy & Data Manager

A professional-grade automated stock picking and data management system for both **US Markets (S&P 500)** and **China A-Shares**.

## 🚀 Key Features

### 1. Automated Stock Picker (`china_market_strategy.py`)
Implements an 8-rule "Tail-End" entry strategy:
- **Filtering**: 3%-5% gain, Volume Ratio > 1, Turnover 5%-10%, Market Cap 5B-20B.
- **Technicals**: 3-day volume expansion, MA5/MA60 trending up.
- **Intraday**: Stronger than market index, daily high in the final 30 minutes.

### 2. Robust Data Infrastructure (`data_manager.py`)
- **Resumable Sync**: Track sync status per ticker to prevent redundant downloads.
- **Corporate Actions**: Automatic detection of stock splits with full history re-sync capabilities.
- **Dual Market Support**: Seamless integration with `yfinance` (US) and `akshare` (China).
- **SQLite Storage**: High-fidelity OHLCV data persistence.

### 3. Management Dashboard (`dashboard_app.py`)
A modern, glassmorphic web UI built with Flask and Chart.js:
- **Real-time Monitoring**: Track total price points and sync success rates.
- **Interactive Charting**: Visualize historical price data for any tracked asset.
- **Manual Overrides**: Trigger incremental or full re-syncs directly from the browser.
- **Audit Trails**: Full execution history and sync logs.

---

## 🛠️ Installation & Setup

### 1. Create Virtual Environment
```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Initialize Data
```powershell
python data_manager.py
```

### 3. Start Dashboard
```powershell
python dashboard_app.py
```
Open your browser at `http://127.0.0.1:5000`.

### 4. Schedule Daily Updates
To run the collection automatically 30 minutes before the closing bell:
```powershell
python setup_scheduler.py
```

---

## 📂 Project Structure
- `data_manager.py`: Core logic for fetching and storing price data.
- `dashboard_app.py`: Flask-based management server.
- `china_market_strategy.py`: Implementation of the 8-rule picking engine.
- `stocks.db`: SQLite database for all price and metadata.
- `templates/index.html`: Modern dashboard front-end.
- `.agent/workflows/`: Step-by-step automation guides.

---

## 🛡️ License
MIT
