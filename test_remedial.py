import sys
sys.stdout.reconfigure(encoding='utf-8')
import os

from database import init_db, save_crawled_courses, get_db
from crawler import SchoolCrawler
from calculator import get_monthly_calculation

init_db()
crawler = SchoolCrawler()
sem_data = crawler.fetch_current_semester('2026-09-19')
save_crawled_courses(sem_data)

calc = get_monthly_calculation('2026-09')
print('\n=== 2026 年 9 月份最新計算結果 (含早自修學習扶助) ===')
print(f"💰 本月預估可領總津貼: {calc['summary']['total_allowance']} 元")
print(f"🌅 早自修學習扶助 (週一、三、四): {calc['summary']['morning_remedial_count']} 堂 -> {calc['summary']['morning_remedial_total']} 元 (@455/堂)")
print(f"📋 代課總額: {calc['summary']['substitute_count']} 堂 -> {calc['summary']['substitute_total']} 元 (@455/堂)")
print(f"🌙 第八節總額: {calc['summary']['period_8_count']} 堂 -> {calc['summary']['period_8_total']} 元 (@540/堂)")
print(f"🔄 調課次數: {calc['summary']['adjusted_count']} 次")

print('\n對帳明細清單 (前 10 筆):')
for item in calc['breakdown_list'][:10]:
    pname = '早自習' if item['period'] == 0 else f"第 {item['period']} 節"
    print(f"  [{item['date']} {item['day_name']}] {pname} | {item['tag']} | {item['subject']} ({item['class_name']}) | 單價: {item['unit_price']} | 金額: {item['amount']} 元")
