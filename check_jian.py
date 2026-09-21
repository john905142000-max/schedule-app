import sqlite3
import sys
sys.stdout.reconfigure(encoding='utf-8')

conn = sqlite3.connect('schedule.db')
c = conn.cursor()
c.execute("SELECT date, day, period, subject, class_name, raw_text FROM courses WHERE raw_text LIKE '%兼%' OR subject LIKE '%兼%' ORDER BY date, period")
rows = c.fetchall()
print(f"Total 兼課 courses: {len(rows)}")
for r in rows[:20]:
    print(r)
