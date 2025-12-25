---
description: How to automate the Closing Bell Strategy
---

# Automation Workflow for Closing Bell Strategy

Follow these steps to set up the automated stock picker.

### 1. Environment Setup
Ensure you have Python installed and the required libraries:
```powershell
pip install akshare pandas numpy requests
```

### 2. Configure the Strategy
The `china_market_strategy.py` script implements all 8 rules:
- **Rules 1-4**: Preliminary volume, turnover, market cap, and gain filters.
- **Rules 5-6**: Daily volume trend and Moving Average checks.
- **Rules 7-8**: Intraday relative strength and entry condition checks.

### 3. Schedule Execution (Windows)
To run this 30 minutes before the market closes (e.g., 2:30 PM Beijing Time):
1. Open **Task Scheduler**.
2. Create a New Task.
3. **Trigger**: Daily at 14:30.
4. **Action**: Start a Program.
   - Program/script: `python.exe`
   - Add arguments: `a:\dev\closingBellStrategy\china_market_strategy.py`

### 4. Set Up Mobile Alerts (Optional)
Modify the script to send a message to your phone via Telegram or PushPlus:
```python
import requests
def send_alert(message):
    token = "YOUR_TOKEN"
    requests.get(f"https://api.telegram.org/bot{token}/sendMessage?chat_id=YOUR_ID&text={message}")
```

### 5. Manual Verification
Always check the **Intraday Trend (分時圖)** manually before entering. The script identifies targets, but the final entry signal (Rule 8) depends on the stock not breaking below the intraday moving average in the final minutes.
