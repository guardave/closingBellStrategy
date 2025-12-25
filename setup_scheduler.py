import os
import sys
import subprocess

def setup_windows_task():
    """Sets up a Windows Task Scheduler job for the data manager."""
    script_path = os.path.abspath("data_manager.py")
    python_exe = sys.executable
    task_name = "StockDataUpdate_Daily"
    
    # Run every day at 6 PM
    command = f'schtasks /create /tn "{task_name}" /tr "{python_exe} {script_path}" /sc daily /st 18:00 /f'
    
    print(f"Executing: {command}")
    try:
        subprocess.run(command, shell=True, check=True)
        print(f"Successfully scheduled task: {task_name}")
    except Exception as e:
        print(f"Error scheduling task: {e}")

if __name__ == "__main__":
    setup_windows_task()
