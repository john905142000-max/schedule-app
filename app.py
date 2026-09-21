import sys
sys.stdout.reconfigure(encoding='utf-8')
import os
import json
import urllib.parse
import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
import sqlite3
import csv
import io
import socket
import threading
import time

from database import init_db, get_db, get_setting, set_setting, save_crawled_courses
from crawler import SchoolCrawler
from calculator import get_available_months, get_monthly_calculation, DAY_NAMES

PORT = int(os.environ.get('PORT', 8088))
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static')

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return '127.0.0.1'

class ScheduleAppHandler(BaseHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        params = urllib.parse.parse_qs(parsed.query)

        # 1. Static Files
        if path == '/' or path == '/index.html':
            html_path = os.path.join(STATIC_DIR, 'index.html')
            if not os.path.exists(html_path):
                html_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'index.html')
            self.serve_file(html_path, 'text/html; charset=utf-8')
            return
        elif path.startswith('/static/'):
            filepath = os.path.join(STATIC_DIR, path[8:])
            if os.path.exists(filepath):
                ext = filepath.split('.')[-1].lower()
                mime_map = {'css': 'text/css', 'js': 'application/javascript', 'html': 'text/html', 'png': 'image/png', 'svg': 'image/svg+xml'}
                self.serve_file(filepath, mime_map.get(ext, 'text/plain'))
                return

        # 2. API: Network Info for Mobile Sharing
        if path == '/api/network-info':
            ip = get_local_ip()
            self.send_json({
                'status': 'ok',
                'local_ip': ip,
                'port': PORT,
                'mobile_url': f"http://{ip}:{PORT}"
            })
            return

        # 3. API: Available Months
        if path == '/api/months':
            months = get_available_months()
            self.send_json({'status': 'ok', 'months': months})
            return

        # 4. API: Monthly Calculation
        if path == '/api/monthly':
            ym = params.get('ym', [datetime.date.today().strftime('%Y-%m')])[0]
            calc_data = get_monthly_calculation(ym)
            self.send_json({'status': 'ok', 'data': calc_data})
            return

        # 5. API: Week Schedule
        if path == '/api/schedule/week':
            date_param = params.get('date', [datetime.date.today().strftime('%Y-%m-%d')])[0]
            
            conn = get_db()
            cursor = conn.cursor()
            
            cursor.execute('SELECT week_str, week_num FROM courses WHERE date = ? LIMIT 1', (date_param,))
            row = cursor.fetchone()
            if not row:
                cursor.execute('SELECT week_str, week_num FROM courses ORDER BY ABS(julianday(date) - julianday(?)) ASC LIMIT 1', (date_param,))
                row = cursor.fetchone()
                
            week_str = row['week_str'] if row else '2026-09-19'
            week_num = row['week_num'] if row else '03週'
            
            cursor.execute('SELECT * FROM courses WHERE week_str = ? ORDER BY day ASC, period ASC', (week_str,))
            course_rows = cursor.fetchall()
            
            cursor.execute('SELECT DISTINCT week_str FROM courses ORDER BY week_str ASC')
            all_w = [r['week_str'] for r in cursor.fetchall()]
            conn.close()
            
            prev_w = None
            next_w = None
            if week_str in all_w:
                idx = all_w.index(week_str)
                if idx > 0: prev_w = all_w[idx - 1]
                if idx < len(all_w) - 1: next_w = all_w[idx + 1]

            grid = {p: {d: None for d in range(1, 6)} for p in range(0, 9)}
            day_dates = {}
            for c in course_rows:
                d = c['day']
                p = c['period']
                if d in range(1, 6) and p in range(0, 9):
                    day_dates[d] = c['date']
                    grid[p][d] = {
                        'id': c['id'],
                        'date': c['date'],
                        'day': d,
                        'period': p,
                        'subject': c['subject'],
                        'class_name': c['class_name'],
                        'raw_text': c['raw_text'],
                        'is_substitute': bool(c['is_substitute']),
                        'is_adjusted': bool(c['is_adjusted']),
                        'adjust_note': c['adjust_note'],
                        'is_period_8': bool(c['is_period_8']),
                        'is_morning_remedial': bool(c['is_morning_remedial']) or (p == 0 and '學習扶助' in (c['subject'] or ''))
                    }

            self.send_json({
                'status': 'ok',
                'week_str': week_str,
                'week_num': week_num,
                'prev_week': prev_w,
                'next_week': next_w,
                'day_dates': day_dates,
                'grid': grid
            })
            return

        # 6. API: Today's Schedule
        if path == '/api/schedule/today':
            today_str = datetime.date.today().strftime('%Y-%m-%d')
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM courses WHERE date = ? ORDER BY period ASC', (today_str,))
            rows = cursor.fetchall()
            conn.close()
            
            today_courses = []
            for c in rows:
                today_courses.append({
                    'id': c['id'],
                    'period': c['period'],
                    'subject': c['subject'],
                    'class_name': c['class_name'],
                    'raw_text': c['raw_text'],
                    'is_substitute': bool(c['is_substitute']),
                    'is_adjusted': bool(c['is_adjusted']),
                    'adjust_note': c['adjust_note'],
                    'is_period_8': bool(c['is_period_8']),
                    'is_morning_remedial': bool(c['is_morning_remedial']) or (c['period'] == 0 and '學習扶助' in (c['subject'] or ''))
                })
                
            self.send_json({
                'status': 'ok',
                'today': today_str,
                'courses': today_courses
            })
            return

        # 7. API: Settings
        if path == '/api/settings':
            sub_rate = get_setting('substitute_rate', '455')
            p8_rate = get_setting('period_8_rate', '540')
            remedial_rate = get_setting('morning_remedial_rate', '455')
            remedial_days = get_setting('morning_remedial_days', '1,3,4')
            last_sync = get_setting('last_sync_time', '')
            teacher_name = get_setting('teacher_name', '施智凱')
            self.send_json({
                'status': 'ok',
                'settings': {
                    'substitute_rate': float(sub_rate),
                    'period_8_rate': float(p8_rate),
                    'morning_remedial_rate': float(remedial_rate),
                    'morning_remedial_days': remedial_days,
                    'last_sync_time': last_sync,
                    'teacher_name': teacher_name
                }
            })
            return

        # 8. API: Export CSV
        if path == '/api/export/csv':
            ym = params.get('ym', [datetime.date.today().strftime('%Y-%m')])[0]
            calc = get_monthly_calculation(ym)
            
            output = io.StringIO()
            writer = csv.writer(output)
            output.write('\ufeff')
            writer.writerow(['施智凱老師 - 課堂津貼與調代課對帳單', f'月份：{ym}'])
            writer.writerow([])
            writer.writerow(['【月度統計摘要】'])
            writer.writerow(['預估津貼總額', f"{calc['summary']['total_allowance']} 元"])
            writer.writerow(['早自習學習扶助堂數', f"{calc['summary']['morning_remedial_count']} 堂", '單價', f"{calc['rates']['morning_remedial_rate']} 元", '扶助金總額', f"{calc['summary']['morning_remedial_total']} 元"])
            writer.writerow(['代課總堂數', f"{calc['summary']['substitute_count']} 堂", '單價', f"{calc['rates']['substitute_rate']} 元", '代課總金額', f"{calc['summary']['substitute_total']} 元"])
            writer.writerow(['第八節總堂數', f"{calc['summary']['period_8_count']} 堂", '單價', f"{calc['rates']['period_8_rate']} 元", '第八節總金額', f"{calc['summary']['period_8_total']} 元"])
            writer.writerow(['調課總次數', f"{calc['summary']['adjusted_count']} 次"])
            writer.writerow([])
            writer.writerow(['【對帳明細列表】'])
            writer.writerow(['日期', '星期', '節次', '班級', '科目/課堂內容', '類型', '單價', '金額', '調課/備註說明'])
            
            for item in calc['breakdown_list']:
                period_str = '早自習' if item['period'] == 0 else f"第 {item['period']} 節"
                writer.writerow([
                    item['date'],
                    item['day_name'],
                    period_str,
                    item['class_name'],
                    item['subject'],
                    item['tag'],
                    item['unit_price'],
                    item['amount'],
                    item['adjust_note']
                ])
                
            csv_bytes = output.getvalue().encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/csv; charset=utf-8')
            self.send_header('Content-Disposition', f'attachment; filename="Schedule_{ym}.csv"')
            self.send_header('Content-Length', str(len(csv_bytes)))
            self.end_headers()
            self.wfile.write(csv_bytes)
            return

        self.send_error(404, "File Not Found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)
        data = json.loads(body.decode('utf-8')) if body else {}

        # 1. API: Trigger Sync with School
        if path == '/api/sync':
            try:
                crawler = SchoolCrawler()
                sem_data = crawler.fetch_current_semester('2026-09-19')
                save_crawled_courses(sem_data)
                last_sync = get_setting('last_sync_time', '')
                self.send_json({
                    'status': 'ok',
                    'message': f'成功同步全學期課表！共更新 {len(sem_data)} 週資料（含早自修學習扶助）。',
                    'last_sync_time': last_sync
                })
            except Exception as e:
                self.send_json({'status': 'error', 'message': str(e)}, status=500)
            return

        # 2. API: Update Settings
        if path == '/api/settings':
            if 'substitute_rate' in data:
                set_setting('substitute_rate', data['substitute_rate'])
            if 'period_8_rate' in data:
                set_setting('period_8_rate', data['period_8_rate'])
            if 'morning_remedial_rate' in data:
                set_setting('morning_remedial_rate', data['morning_remedial_rate'])
            if 'morning_remedial_days' in data:
                set_setting('morning_remedial_days', data['morning_remedial_days'])
            if 'teacher_name' in data:
                set_setting('teacher_name', data['teacher_name'])
                
            try:
                crawler = SchoolCrawler()
                sem_data = crawler.fetch_current_semester('2026-09-19')
                save_crawled_courses(sem_data)
            except:
                pass
                
            self.send_json({'status': 'ok', 'message': '設定已成功儲存並更新課表！'})
            return

        # 3. API: Add Manual Record
        if path == '/api/manual/add':
            date = data.get('date')
            period = int(data.get('period', 0))
            class_name = data.get('class_name', '')
            subject = data.get('subject', '')
            record_type = data.get('record_type', 'substitute')
            amount = float(data.get('amount', 0))
            note = data.get('note', '')

            conn = get_db()
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO manual_records (date, period, class_name, subject, record_type, amount, note)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (date, period, class_name, subject, record_type, amount, note))
            conn.commit()
            conn.close()
            self.send_json({'status': 'ok', 'message': '手動課堂紀錄新增成功！'})
            return

        # 4. API: Delete Manual Record
        if path == '/api/manual/delete':
            rec_id = data.get('id')
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute('DELETE FROM manual_records WHERE id = ?', (rec_id,))
            conn.commit()
            conn.close()
            self.send_json({'status': 'ok', 'message': '紀錄已刪除！'})
            return

        self.send_error(404, "Unknown API")

    def serve_file(self, filepath, content_type):
        try:
            with open(filepath, 'rb') as f:
                content = f.read()
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        except Exception as e:
            self.send_error(500, f"Error reading file: {e}")

def background_daily_sync_worker():
    """Cloud Auto-Sync: Automatically syncs with school once every 12 hours."""
    while True:
        try:
            print("[Cloud Background Worker] 正在執行例行校網課表自動同步...")
            crawler = SchoolCrawler()
            sem_data = crawler.fetch_current_semester('2026-09-19')
            save_crawled_courses(sem_data)
            print("[Cloud Background Worker] ✅ 自動同步完成！")
        except Exception as e:
            print(f"[Cloud Background Worker] ⚠️ 同步錯誤: {e}")
        time.sleep(12 * 3600)

def run_server(port=PORT):
    init_db()
    
    # Start auto sync in background thread
    t = threading.Thread(target=background_daily_sync_worker, daemon=True)
    t.start()
    
    server_address = ('0.0.0.0', port)
    httpd = HTTPServer(server_address, ScheduleAppHandler)
    local_ip = get_local_ip()
    print(f"🚀 課表管理系統已啟動！(Port: {port})")
    print(f"   💻 本機電腦瀏覽：http://127.0.0.1:{port}")
    print(f"   📱 手機/區網瀏覽：http://{local_ip}:{port}")
    httpd.serve_forever()

if __name__ == '__main__':
    run_server()
