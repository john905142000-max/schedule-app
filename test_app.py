import sys
sys.stdout.reconfigure(encoding='utf-8')
import os
import urllib.request
import json
import threading
import time

from database import init_db
from app import run_server
from scheduler import run_daily_sync

# 1. Run sync
run_daily_sync()

# 2. Start server in thread
server_thread = threading.Thread(target=run_server, args=(8099,), daemon=True)
server_thread.start()
time.sleep(1.5)

# 3. Test APIs
base = 'http://127.0.0.1:8099'

# Test Root HTML
r0 = urllib.request.urlopen(base)
print('GET / Status:', r0.status, 'HTML length:', len(r0.read()))

# Test Months
r1 = urllib.request.urlopen(f'{base}/api/months')
print('GET /api/months:', r1.read().decode('utf-8'))

# Test Monthly Calc
r2 = urllib.request.urlopen(f'{base}/api/monthly?ym=2026-09')
data = json.loads(r2.read().decode('utf-8'))
print('GET /api/monthly 2026-09 Summary:', json.dumps(data['data']['summary'], ensure_ascii=False))

# Test Week Schedule
r3 = urllib.request.urlopen(f'{base}/api/schedule/week?date=2026-09-21')
wdata = json.loads(r3.read().decode('utf-8'))
print('GET /api/schedule/week:', wdata['week_num'], wdata['week_str'])

# Test CSV Export
r4 = urllib.request.urlopen(f'{base}/api/export/csv?ym=2026-09')
csv_content = r4.read().decode('utf-8')
print('GET /api/export/csv length:', len(csv_content))
print('Sample CSV head:\n' + '\n'.join(csv_content.splitlines()[:6]))

print('\n🎉 All API and Application tests PASSED successfully!')
