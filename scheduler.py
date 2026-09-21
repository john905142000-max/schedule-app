import sys
sys.stdout.reconfigure(encoding='utf-8')
import datetime
import os

from crawler import SchoolCrawler
from database import init_db, save_crawled_courses, get_setting

def run_daily_sync():
    print(f"[{datetime.datetime.now()}] 🔄 開始執行施智凱老師課表自動同步...")
    init_db()
    
    crawler = SchoolCrawler()
    today_str = datetime.date.today().strftime('%Y-%m-%d')
    
    try:
        sem_data = crawler.fetch_current_semester(today_str)
        save_crawled_courses(sem_data)
        print(f"[{datetime.datetime.now()}] ✅ 每日同步成功！共更新 {len(sem_data)} 週課表資料。")
    except Exception as e:
        print(f"[{datetime.datetime.now()}] ❌ 同步發生錯誤: {e}")

if __name__ == '__main__':
    run_daily_sync()
