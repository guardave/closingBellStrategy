from flask import Flask, render_template, jsonify, request
import pandas as pd
import sqlite3
import os

app = Flask(__name__)
DB_PATH = "stocks.db"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/stats')
def stats():
    conn = get_db_connection()
    total_tickers = conn.execute('SELECT COUNT(*) FROM tickers').fetchone()[0]
    total_prices = conn.execute('SELECT COUNT(*) FROM price_data').fetchone()[0]
    manual_flags = conn.execute('SELECT COUNT(*) FROM tickers WHERE manual_intervention = 1').fetchone()[0]
    conn.close()
    return jsonify({
        'total_tickers': total_tickers,
        'total_prices': total_prices,
        'manual_flags': manual_flags
    })

@app.route('/api/tickers')
def tickers():
    conn = get_db_connection()
    tickers = pd.read_sql_query("SELECT * FROM tickers ORDER BY symbol ASC", conn)
    conn.close()
    return tickers.to_json(orient="records")

@app.route('/api/prices/<symbol>')
def prices(symbol):
    conn = get_db_connection()
    # Get last 100 entries for the chart
    prices = pd.read_sql_query("""
        SELECT date, open, high, low, close, volume 
        FROM price_data 
        WHERE symbol = ? 
        ORDER BY date ASC
    """, conn, params=(symbol,))
    conn.close()
    return prices.to_json(orient="records")

@app.route('/api/logs')
def logs():
    conn = get_db_connection()
    logs = pd.read_sql_query("SELECT * FROM sync_logs ORDER BY timestamp DESC LIMIT 100", conn)
    conn.close()
    return logs.to_json(orient="records")

@app.route('/api/sync/<symbol>', methods=['POST'])
def sync_ticker(symbol):
    data = request.json
    force_full = data.get('force_full', False)
    
    from data_manager import DataManager
    dm = DataManager()
    
    # Get market from DB
    conn = get_db_connection()
    res = conn.execute("SELECT market FROM tickers WHERE symbol = ?", (symbol,)).fetchone()
    conn.close()
    
    if res:
        dm.sync_ticker(symbol, market=res['market'], force_full=force_full)
        return jsonify({'status': 'success'})
    return jsonify({'status': 'error', 'message': 'Ticker not found'}), 404

@app.route('/api/sync_all', methods=['POST'])
def sync_all():
    from data_manager import DataManager
    dm = DataManager()
    # Run in a separate thread or just simple for this demo
    # For now, just run a small batch to keep it responsive
    dm.run_batch_sync(batch_size=10)
    return jsonify({'status': 'success'})

@app.route('/api/toggle_manual', methods=['POST'])
def toggle_manual():
    data = request.json
    symbol = data.get('symbol')
    status = data.get('status')
    conn = get_db_connection()
    conn.execute("UPDATE tickers SET manual_intervention = ? WHERE symbol = ?", (status, symbol))
    conn.commit()
    conn.close()
    return jsonify({'status': 'success'})

if __name__ == '__main__':
    app.run(debug=True, port=5000)
