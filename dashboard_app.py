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

@app.route('/api/logs')
def logs():
    conn = get_db_connection()
    logs = pd.read_sql_query("SELECT * FROM sync_logs ORDER BY timestamp DESC LIMIT 100", conn)
    conn.close()
    return logs.to_json(orient="records")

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
