# main.py — one-click launcher (LIVE + Telegram)
import threading, time
from pathlib import Path

# ---- LIVE executor (đặt pending, hủy đối ứng, trailing, đóng cuối phiên)
from exec.run_live import main_once as live_once

# ---- Telegram listener (/profit, /open, /pendings)
from exec.teleloop import main as teleloop_main

ROOT = Path(__file__).resolve().parent

def live_loop(interval=30):
    while True:
        try:
            live_once(debug=True)   # một vòng: guards -> place/trail/flat
        except Exception as e:
            print("[LIVE ERROR]", e)
        time.sleep(interval)

if __name__ == "__main__":
    print("Starting EURUSD bot (LIVE + Telegram)…")
    t1 = threading.Thread(target=live_loop, args=(30,), daemon=True)      # mỗi 30s
    t2 = threading.Thread(target=teleloop_main, daemon=True)              # lắng nghe lệnh
    t1.start(); t2.start()
    try:
        while True: time.sleep(3600)
    except KeyboardInterrupt:
        print("Shutting down…")
