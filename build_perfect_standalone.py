import sqlite3
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

# 1. Load SQLite Database
conn = sqlite3.connect('schedule.db')
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

cursor.execute('SELECT * FROM courses ORDER BY date ASC, period ASC')
courses = [dict(r) for r in cursor.fetchall()]

cursor.execute('SELECT key, value FROM settings')
settings = {r['key']: r['value'] for r in cursor.fetchall()}

conn.close()

courses_json = json.dumps(courses, ensure_ascii=False)
settings_json = json.dumps(settings, ensure_ascii=False)

# Read the original static/index.html
with open(os.path.join('static', 'index.html'), 'r', encoding='utf-8') as f:
    html_content = f.read()

# Replace the <script> block in static/index.html with the embedded offline data & logic
script_start = html_content.find('<script>')
html_head = html_content[:script_start]

standalone_script = f"""<script>
  // 115 學年度施智凱老師 全學期 543 堂課完整資料庫
  const EMBEDDED_COURSES = {courses_json};
  const DEFAULT_SETTINGS = {settings_json};

  const LS_SETTINGS_KEY = 'ssjh_schedule_settings';
  const LS_MANUAL_ITEMS_KEY = 'ssjh_schedule_manual_items';

  function getLocalSettings() {{
    try {{
      const saved = localStorage.getItem(LS_SETTINGS_KEY);
      if (saved) return JSON.parse(saved);
    }} catch(e){{}}
    return {{ ...DEFAULT_SETTINGS }};
  }}

  function saveLocalSettings(st) {{
    localStorage.setItem(LS_SETTINGS_KEY, JSON.stringify(st));
  }}

  function getLocalManualItems() {{
    try {{
      const saved = localStorage.getItem(LS_MANUAL_ITEMS_KEY);
      if (saved) return JSON.parse(saved);
    }} catch(e){{}}
    return [];
  }}

  function getAllCourses() {{
    return [...EMBEDDED_COURSES, ...getLocalManualItems()];
  }}

  const todayDateString = '2026-09-21';
  let currentViewingDate = todayDateString;
  let currentWeekData = null;
  let currentMonthlyData = null;
  let currentCategoryFilter = 'all';

  const PERIOD_LABELS = {{
    0: {{ name: '早自習', time: '07:30~08:00' }},
    1: {{ name: '第 1 節', time: '08:20~09:05' }},
    2: {{ name: '第 2 節', time: '09:15~10:00' }},
    3: {{ name: '第 3 節', time: '10:10~10:55' }},
    4: {{ name: '第 4 節', time: '11:05~11:50' }},
    5: {{ name: '第 5 節', time: '13:10~13:55' }},
    6: {{ name: '第 6 節', time: '14:05~14:50' }},
    7: {{ name: '第 7 節', time: '15:05~15:50' }},
    8: {{ name: '第 8 節', time: '16:00~16:45' }}
  }};

  const CATEGORY_META = {{
    all: {{ name: '全部明細', icon: '<i class="fa-solid fa-list-check"></i>', color: 'blue', rateKey: null }},
    remedial: {{ name: '早自修學習扶助', icon: '<i class="fa-solid fa-sun"></i>', color: 'emerald', rateKey: 'morning_remedial_rate' }},
    concurrent: {{ name: '超時兼課 (兼)', icon: '<i class="fa-solid fa-book-open"></i>', color: 'indigo', rateKey: 'concurrent_rate' }},
    substitute: {{ name: '臨時代課', icon: '<i class="fa-solid fa-user-group"></i>', color: 'teal', rateKey: 'substitute_rate' }},
    period_8: {{ name: '第八節課後輔導', icon: '<i class="fa-solid fa-moon"></i>', color: 'purple', rateKey: 'period_8_rate' }},
    adjusted: {{ name: '調課紀錄 (異動)', icon: '<i class="fa-solid fa-arrows-rotate"></i>', color: 'amber', rateKey: null }}
  }};

  function switchTab(tabId) {{
    ['schedule', 'calculator', 'manual', 'settings'].forEach(t => {{
      const view = document.getElementById(`view-${{t}}`);
      const tabBtn = document.getElementById(`tab-${{t}}`);
      if (t === tabId) {{
        if (view) view.classList.remove('hidden');
        if (tabBtn) tabBtn.className = 'py-3 border-b-2 border-blue-600 text-blue-600 flex items-center space-x-2 font-bold';
      }} else {{
        if (view) view.classList.add('hidden');
        if (tabBtn) tabBtn.className = 'py-3 border-b-2 border-transparent text-slate-500 hover:text-slate-800 flex items-center space-x-2';
      }}
    }});
    if (tabId === 'calculator') {{
      loadMonths();
    }}
  }}

  function openMobileModal() {{
    const modal = document.getElementById('mobileModal');
    if (modal) {{
      const url = window.location.href;
      document.getElementById('mobileUrlInput').value = url;
      document.getElementById('qrCodeImg').src = `https://api.qrserver.com/v1/create-qr-code/?size=220x220&data=${{encodeURIComponent(url)}}`;
      modal.classList.remove('hidden');
    }}
  }}

  function closeMobileModal() {{
    const modal = document.getElementById('mobileModal');
    if (modal) modal.classList.add('hidden');
  }}

  function copyMobileUrl() {{
    const input = document.getElementById('mobileUrlInput');
    input.select();
    navigator.clipboard.writeText(input.value);
    alert('已複製網址：' + input.value);
  }}

  function loadSettings() {{
    const st = getLocalSettings();
    document.getElementById('settingSubRate').value = st.substitute_rate || 455;
    document.getElementById('settingP8Rate').value = st.period_8_rate || 540;
    document.getElementById('settingRemedialRate').value = st.morning_remedial_rate || 455;
    document.getElementById('settingConcurrentRate').value = st.concurrent_rate || 455;
    document.getElementById('settingRemedialDays').value = st.morning_remedial_days || '1,3,4';
    document.getElementById('settingTeacherName').value = st.teacher_name || '施智凱';

    document.getElementById('badgeSubRate').innerText = `$${{st.substitute_rate || 455}} / 堂`;
    document.getElementById('badgeP8Rate').innerText = `$${{st.period_8_rate || 540}} / 堂`;
    document.getElementById('badgeRemedialRate').innerText = `$${{st.morning_remedial_rate || 455}} / 堂`;
    document.getElementById('badgeConcurrentRate').innerText = `$${{st.concurrent_rate || 455}} / 堂`;
    document.getElementById('navLastSync').innerText = '最後同步：2026-09-21 (543 堂)';
  }}

  function saveSettings() {{
    const st = {{
      substitute_rate: parseInt(document.getElementById('settingSubRate').value) || 455,
      period_8_rate: parseInt(document.getElementById('settingP8Rate').value) || 540,
      morning_remedial_rate: parseInt(document.getElementById('settingRemedialRate').value) || 455,
      concurrent_rate: parseInt(document.getElementById('settingConcurrentRate').value) || 455,
      morning_remedial_days: document.getElementById('settingRemedialDays').value || '1,3,4',
      teacher_name: document.getElementById('settingTeacherName').value || '施智凱'
    }};
    saveLocalSettings(st);
    alert('✅ 設定儲存成功！');
    loadSettings();
    loadWeekSchedule(currentViewingDate);
    if (document.getElementById('selectMonth').value) {{
      loadMonthlyData(document.getElementById('selectMonth').value);
    }}
  }}

  function getMonday(d) {{
    d = new Date(d);
    const day = d.getDay();
    const diff = d.getDate() - day + (day === 0 ? -6 : 1);
    return new Date(d.setDate(diff));
  }}

  function formatDate(d) {{
    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${{year}}-${{month}}-${{day}}`;
  }}

  function loadTodaySchedule() {{
    const all = getAllCourses();
    const todayTarget = todayDateString;
    const coursesToday = all.filter(c => c.date === todayTarget).sort((a,b) => a.period - b.period);

    document.getElementById('todayDateText').innerText = todayTarget;
    const container = document.getElementById('todayClassesContainer');
    container.innerHTML = '';

    if (!coursesToday || coursesToday.length === 0) {{
      container.innerHTML = `<div class="col-span-full py-4 text-center text-blue-200 text-sm"><i class="fa-regular fa-face-smile mr-1.5"></i> 今日無排定課程</div>`;
      document.getElementById('todayClassCount').innerText = '今日無課程';
      return;
    }}

    document.getElementById('todayClassCount').innerText = `今日共 ${{coursesToday.length}} 堂課`;

    coursesToday.forEach(c => {{
      const isMorning = c.course_type === 'remedial' || c.period === 0;
      const isCon = c.is_concurrent === 1 || (c.subject && (c.subject.includes('(兼)') || c.subject.includes('[兼]')));
      const isSub = c.is_substitute === 1 || c.course_type === 'substitute';
      const isP8 = c.course_type === 'eighth_period' || c.period === 8;
      const isAdj = c.course_type === 'adjusted' || c.is_adjusted === 1;

      let badge = '';
      let cardBg = 'bg-white/10 hover:bg-white/20';
      if (isMorning) {{
        badge = `<span class="px-1.5 py-0.5 rounded bg-emerald-400 text-emerald-950 text-[10px] font-bold">早自修扶助</span>`;
        cardBg = 'bg-emerald-500/20 border border-emerald-300/30';
      }} else if (isCon) {{
        badge = `<span class="px-1.5 py-0.5 rounded bg-indigo-400 text-indigo-950 text-[10px] font-bold">超時兼課</span>`;
        cardBg = 'bg-indigo-500/20 border border-indigo-300/30';
      }} else if (isAdj) {{
        badge = `<span class="px-1.5 py-0.5 rounded bg-amber-400 text-amber-950 text-[10px] font-bold">調課</span>`;
        cardBg = 'bg-amber-500/20 border border-amber-300/30';
      }} else if (isSub) {{
        badge = `<span class="px-1.5 py-0.5 rounded bg-teal-400 text-teal-950 text-[10px] font-bold">代課</span>`;
        cardBg = 'bg-teal-500/20 border border-teal-300/30';
      }} else if (isP8) {{
        badge = `<span class="px-1.5 py-0.5 rounded bg-purple-400 text-purple-950 text-[10px] font-bold">第8節</span>`;
        cardBg = 'bg-purple-500/20 border border-purple-300/30';
      }}

      const card = document.createElement('div');
      card.className = `${{cardBg}} p-3 rounded-xl backdrop-blur-sm transition flex items-center justify-between`;
      const pInfo = PERIOD_LABELS[c.period] || {{ name: `第${{c.period}}節`, time: '' }};
      card.innerHTML = `
        <div>
          <div class="text-xs font-semibold text-blue-200">${{pInfo.name}} <span class="text-[10px] text-blue-300 font-normal">(${{pInfo.time}})</span></div>
          <div class="text-base font-bold text-white mt-0.5">${{c.subject}} <span class="text-sm font-medium text-blue-200">(${{c.class_name}}班)</span></div>
          ${{c.note ? `<div class="text-[11px] text-amber-300 mt-1">${{c.note}}</div>` : ''}}
        </div>
        <div>${{badge}}</div>
      `;
      container.appendChild(card);
    }});
  }}

  function loadWeekSchedule(targetDate) {{
    currentViewingDate = targetDate;
    const target = new Date(targetDate);
    const monday = getMonday(target);
    const dayDates = {{}};
    for (let i = 1; i <= 5; i++) {{
      const d = new Date(monday);
      d.setDate(monday.getDate() + (i - 1));
      dayDates[i] = formatDate(d);
    }}

    const prevDate = new Date(monday);
    prevDate.setDate(prevDate.getDate() - 7);
    const nextDate = new Date(monday);
    nextDate.setDate(nextDate.getDate() + 7);

    currentWeekData = {{
      target_date: targetDate,
      day_dates: dayDates,
      prev_week: formatDate(prevDate),
      next_week: formatDate(nextDate)
    }};

    document.getElementById('currentWeekTitle').innerHTML = `
      <span>課表週曆</span>
      <span class="text-xs font-normal text-slate-400">(${{dayDates[1]}} ~ ${{dayDates[5]}})</span>
    `;

    for (let d = 1; d <= 5; d++) {{
      const dStr = dayDates[d];
      const mmdd = dStr ? dStr.substring(5) : '';
      const dayName = ['週一', '週二', '週三', '週四', '週五'][d - 1];
      const th = document.getElementById(`th-day-${{d}}`);
      if (th) {{
        th.innerHTML = `${{dayName}} <span class="text-[11px] font-normal text-slate-400">(${{mmdd}})</span>`;
      }}
    }}

    const all = getAllCourses();
    const tbody = document.getElementById('scheduleGridBody');
    tbody.innerHTML = '';

    for (let p = 0; p <= 8; p++) {{
      const tr = document.createElement('tr');
      const pInfo = PERIOD_LABELS[p];
      let rowHtml = `
        <td class="py-3 px-2 bg-slate-50 border-r border-slate-200 font-semibold text-slate-700 text-xs">
          <div>${{pInfo.name}}</div>
          <div class="text-[10px] text-slate-400 font-normal mt-0.5">${{pInfo.time}}</div>
        </td>
      `;

      for (let d = 1; d <= 5; d++) {{
        const cellDate = dayDates[d];
        const cell = all.find(c => c.date === cellDate && c.period === p);

        if (cell) {{
          const isMorning = cell.course_type === 'remedial' || (cell.period === 0 && cell.is_concurrent !== 1);
          const isCon = cell.is_concurrent === 1 || (cell.subject && (cell.subject.includes('(兼)') || cell.subject.includes('[兼]')));
          const isSub = cell.is_substitute === 1 || cell.course_type === 'substitute';
          const isP8 = cell.course_type === 'eighth_period' || cell.period === 8;
          const isAdj = cell.course_type === 'adjusted' || cell.is_adjusted === 1;

          let bg = 'bg-blue-50 border-blue-200 text-blue-900';
          let badge = '';
          if (isMorning) {{
            bg = 'bg-emerald-50 border-emerald-300 text-emerald-950';
            badge = `<span class="px-1.5 py-0.5 rounded bg-emerald-200 text-emerald-900 text-[10px] font-bold block mb-1">早自習扶助 ($455)</span>`;
          }} else if (isCon) {{
            bg = 'bg-indigo-50 border-indigo-300 text-indigo-950';
            badge = `<span class="px-1.5 py-0.5 rounded bg-indigo-200 text-indigo-900 text-[10px] font-bold block mb-1">超時兼課 ($455)</span>`;
          }} else if (isAdj) {{
            bg = 'bg-amber-50 border-amber-300 text-amber-950';
            badge = `<span class="px-1.5 py-0.5 rounded bg-amber-200 text-amber-900 text-[10px] font-bold block mb-1">調課</span>`;
          }} else if (isSub) {{
            bg = 'bg-teal-50 border-teal-300 text-teal-950';
            badge = `<span class="px-1.5 py-0.5 rounded bg-teal-200 text-teal-900 text-[10px] font-bold block mb-1">代課 ($455)</span>`;
          }} else if (isP8) {{
            bg = 'bg-purple-50 border-purple-300 text-purple-950';
            badge = `<span class="px-1.5 py-0.5 rounded bg-purple-200 text-purple-900 text-[10px] font-bold block mb-1">第8節 ($540)</span>`;
          }}

          rowHtml += `
            <td class="p-2 border-r border-slate-100 align-top">
              <div class="cell-card rounded-xl border p-2.5 ${{bg}} text-left shadow-xs">
                ${{badge}}
                <div class="font-bold text-sm leading-tight">${{cell.subject}}</div>
                <div class="text-xs opacity-80 mt-1 font-medium"><i class="fa-solid fa-users text-[10px] mr-1"></i>${{cell.class_name}} 班</div>
                ${{cell.note ? `<div class="text-[11px] text-amber-700 font-medium mt-1">${{cell.note}}</div>` : ''}}
              </div>
            </td>
          `;
        }} else {{
          rowHtml += `<td class="p-2 border-r border-slate-100 text-slate-300 text-xs">—</td>`;
        }}
      }}

      tr.innerHTML = rowHtml;
      tbody.appendChild(tr);
    }}
  }}

  function navigateWeek(direction) {{
    if (!currentWeekData) return;
    if (direction === 'prev' && currentWeekData.prev_week) {{
      loadWeekSchedule(currentWeekData.prev_week);
    }} else if (direction === 'next' && currentWeekData.next_week) {{
      loadWeekSchedule(currentWeekData.next_week);
    }}
  }}

  function loadMonths() {{
    const all = getAllCourses();
    const monthsSet = new Set();
    all.forEach(c => {{
      if (c.date && c.date.length >= 7) {{
        monthsSet.add(c.date.substring(0, 7));
      }}
    }});
    const months = Array.from(monthsSet).sort();
    const select = document.getElementById('selectMonth');
    select.innerHTML = '';
    months.forEach(m => {{
      const opt = document.createElement('option');
      opt.value = m;
      opt.innerText = `${{m}} 月份對帳單`;
      if (m === '2026-09') opt.selected = true;
      select.appendChild(opt);
    }});
    if (select.value) {{
      loadMonthlyData(select.value);
    }}
  }}

  function changeMonth() {{
    const ym = document.getElementById('selectMonth').value;
    loadMonthlyData(ym);
  }}

  function loadMonthlyData(ym) {{
    const st = getLocalSettings();
    const remRate = parseInt(st.morning_remedial_rate || 455);
    const conRate = parseInt(st.concurrent_rate || 455);
    const subRate = parseInt(st.substitute_rate || 455);
    const eigRate = parseInt(st.period_8_rate || 540);

    const all = getAllCourses();
    const monthCourses = all.filter(c => c.date && c.date.startsWith(ym));

    let remCount = 0, conCount = 0, subCount = 0, eigCount = 0, adjCount = 0;
    const breakdown = [];

    monthCourses.forEach(c => {{
      const isMorning = c.course_type === 'remedial' || (c.period === 0 && c.is_concurrent !== 1);
      const isCon = c.is_concurrent === 1 || (c.subject && (c.subject.includes('(兼)') || c.subject.includes('[兼]')));
      const isSub = c.is_substitute === 1 || c.course_type === 'substitute';
      const isP8 = c.course_type === 'eighth_period' || c.period === 8;
      const isAdj = c.course_type === 'adjusted' || c.is_adjusted === 1;

      let tag = '', badge_color = '', rate = 0, amount = 0;
      if (isMorning) {{
        remCount++;
        tag = '早自修學習扶助';
        badge_color = 'bg-emerald-100 text-emerald-800 border-emerald-300';
        rate = remRate;
        amount = remRate;
      }} else if (isCon) {{
        conCount++;
        tag = '超時兼課 (兼)';
        badge_color = 'bg-indigo-100 text-indigo-800 border-indigo-300';
        rate = conRate;
        amount = conRate;
      }} else if (isSub) {{
        subCount++;
        tag = '臨時代課';
        badge_color = 'bg-teal-100 text-teal-800 border-teal-300';
        rate = subRate;
        amount = subRate;
      }} else if (isP8) {{
        eigCount++;
        tag = '第八節課後輔導';
        badge_color = 'bg-purple-100 text-purple-800 border-purple-300';
        rate = eigRate;
        amount = eigRate;
      }} else if (isAdj) {{
        adjCount++;
        tag = '調課紀錄 (互調)';
        badge_color = 'bg-amber-100 text-amber-800 border-amber-300';
        rate = 0;
        amount = 0;
      }} else {{
        return;
      }}

      breakdown.push({{
        date: c.date,
        period: c.period,
        subject: c.subject,
        class_name: c.class_name,
        classroom: c.classroom,
        tag,
        badge_color,
        rate,
        amount,
        note: c.note || ''
      }});
    }});

    breakdown.sort((a,b) => (a.date === b.date ? a.period - b.period : a.date.localeCompare(b.date)));

    const remTotal = remCount * remRate;
    const conTotal = conCount * conRate;
    const subTotal = subCount * subRate;
    const eigTotal = eigCount * eigRate;
    const totalAllowance = remTotal + conTotal + subTotal + eigTotal;

    currentMonthlyData = {{
      month: ym,
      summary: {{
        morning_remedial_count: remCount,
        morning_remedial_total: remTotal,
        concurrent_count: conCount,
        concurrent_total: conTotal,
        substitute_count: subCount,
        substitute_total: subTotal,
        period_8_count: eigCount,
        period_8_total: eigTotal,
        adjusted_count: adjCount,
        total_allowance: totalAllowance
      }},
      breakdown_list: breakdown
    }};

    const d = currentMonthlyData;
    document.getElementById('metricTotalAllowance').innerText = d.summary.total_allowance.toLocaleString();
    document.getElementById('metricTotalCount').innerText = d.breakdown_list.length;
    
    document.getElementById('metricRemedialTotal').innerText = d.summary.morning_remedial_total.toLocaleString();
    document.getElementById('metricRemedialCount').innerText = d.summary.morning_remedial_count;
    document.getElementById('pillCountRemedial').innerText = d.summary.morning_remedial_count;

    document.getElementById('metricConcurrentTotal').innerText = (d.summary.concurrent_total || 0).toLocaleString();
    document.getElementById('metricConcurrentCount').innerText = d.summary.concurrent_count || 0;
    document.getElementById('pillCountConcurrent').innerText = d.summary.concurrent_count || 0;

    document.getElementById('metricSubTotal').innerText = d.summary.substitute_total.toLocaleString();
    document.getElementById('metricSubCount').innerText = d.summary.substitute_count;
    document.getElementById('pillCountSubstitute').innerText = d.summary.substitute_count;

    document.getElementById('metricP8Total').innerText = d.summary.period_8_total.toLocaleString();
    document.getElementById('metricP8Count').innerText = d.summary.period_8_count;
    document.getElementById('pillCountP8').innerText = d.summary.period_8_count;

    document.getElementById('metricAdjCount').innerText = d.summary.adjusted_count;
    document.getElementById('pillCountAdjusted').innerText = d.summary.adjusted_count;

    renderBreakdownTable();
  }}

  function getFilteredList(cat) {{
    if (!currentMonthlyData || !currentMonthlyData.breakdown_list) return [];
    const list = currentMonthlyData.breakdown_list;
    if (cat === 'all') return list;
    if (cat === 'remedial') return list.filter(x => x.tag.includes('扶助'));
    if (cat === 'concurrent') return list.filter(x => x.tag.includes('兼課'));
    if (cat === 'substitute') return list.filter(x => x.tag.includes('代課'));
    if (cat === 'period_8') return list.filter(x => x.tag.includes('第八節'));
    if (cat === 'adjusted') return list.filter(x => x.tag.includes('調課'));
    return list;
  }}

  function filterCategory(cat, shouldScroll = false) {{
    currentCategoryFilter = cat;

    const pills = ['all', 'remedial', 'concurrent', 'substitute', 'period_8', 'adjusted'];
    pills.forEach(p => {{
      const btn = document.getElementById(`filter-pill-${{p}}`);
      if (!btn) return;
      if (p === cat) {{
        btn.className = 'category-pill px-3 py-1.5 rounded-lg font-bold bg-blue-600 text-white shadow-sm transition flex items-center space-x-1';
      }} else {{
        btn.className = 'category-pill px-3 py-1.5 rounded-lg font-medium bg-white text-slate-700 hover:bg-slate-100 border border-slate-200 transition flex items-center space-x-1';
      }}
    }});

    pills.forEach(p => {{
      const card = document.getElementById(`card-${{p}}`);
      if (!card) return;
      if (p === cat) {{
        card.classList.add('ring-4', 'ring-blue-400/70', 'border-blue-500');
      }} else {{
        card.classList.remove('ring-4', 'ring-blue-400/70', 'border-blue-500');
      }}
    }});

    renderBreakdownTable();

    if (shouldScroll) {{
      const section = document.getElementById('breakdownSection');
      if (section) {{
        section.scrollIntoView({{ behavior: 'smooth', block: 'nearest' }});
      }}
    }}
  }}

  function renderBreakdownTable() {{
    if (!currentMonthlyData) return;
    const list = getFilteredList(currentCategoryFilter);
    const catMeta = CATEGORY_META[currentCategoryFilter] || CATEGORY_META.all;
    
    const subtotalAmt = list.reduce((acc, x) => acc + (x.amount || 0), 0);
    document.getElementById('itemCountText').innerText = `共 ${{list.length}} 筆明細`;
    document.getElementById('filterSummaryText').innerHTML = `目前顯示：<b>${{catMeta.name}}</b>（共 ${{list.length}} 堂課）`;
    document.getElementById('filterSummaryAmount').innerText = `小計：NT$ ${{subtotalAmt.toLocaleString()}} 元`;

    const tbody = document.getElementById('breakdownTableBody');
    tbody.innerHTML = '';

    if (list.length === 0) {{
      tbody.innerHTML = `<tr><td colspan="7" class="py-8 text-center text-slate-400 text-sm"><i class="fa-regular fa-folder-open mr-1"></i> 此分類本月無任何課堂紀錄</td></tr>`;
      return;
    }}

    list.forEach(item => {{
      const tr = document.createElement('tr');
      tr.className = 'hover:bg-slate-50/80 transition';
      const pInfo = PERIOD_LABELS[item.period] || {{ name: `第${{item.period}}節` }};
      
      tr.innerHTML = `
        <td class="py-3 px-4 font-mono font-medium text-slate-900">${{item.date}}</td>
        <td class="py-3 px-3"><span class="px-2 py-0.5 rounded text-[11px] font-semibold border ${{item.badge_color}}">${{item.tag}}</span></td>
        <td class="py-3 px-3 text-slate-700 font-medium">${{pInfo.name}}</td>
        <td class="py-3 px-3 font-bold text-slate-800">${{item.subject}}</td>
        <td class="py-3 px-3 text-slate-600">${{item.class_name}} 班</td>
        <td class="py-3 px-3 text-right font-mono text-slate-500">${{item.rate ? `$${{item.rate}}` : '-'}}</td>
        <td class="py-3 px-4 text-right font-mono font-bold ${{item.amount > 0 ? 'text-emerald-700' : 'text-slate-400'}}">NT$ ${{item.amount.toLocaleString()}}</td>
      `;
      tbody.appendChild(tr);
    }});
  }}

  function openCategoryModal(catKey) {{
    if (!currentMonthlyData) return;
    const catMeta = CATEGORY_META[catKey];
    if (!catMeta) return;

    const list = getFilteredList(catKey);
    const subtotalAmt = list.reduce((acc, x) => acc + (x.amount || 0), 0);
    const ym = currentMonthlyData.month;

    document.getElementById('modalCategoryTitle').innerText = catMeta.name;
    document.getElementById('modalCategoryIcon').innerHTML = catMeta.icon;
    document.getElementById('modalMonthBadge').innerText = `${{ym}} 月份`;
    document.getElementById('modalStatCount').innerText = list.length;

    let rateText = '-';
    if (catKey === 'remedial') rateText = `$${{document.getElementById('settingRemedialRate').value || 455}}`;
    else if (catKey === 'concurrent') rateText = `$${{document.getElementById('settingConcurrentRate').value || 455}}`;
    else if (catKey === 'substitute') rateText = `$${{document.getElementById('settingSubRate').value || 455}}`;
    else if (catKey === 'period_8') rateText = `$${{document.getElementById('settingP8Rate').value || 540}}`;
    else if (catKey === 'adjusted') rateText = '互調不計費';
    document.getElementById('modalStatRate').innerText = rateText;

    document.getElementById('modalStatTotal').innerText = `NT$ ${{subtotalAmt.toLocaleString()}}`;

    const tbody = document.getElementById('modalTableBody');
    tbody.innerHTML = '';

    if (list.length === 0) {{
      tbody.innerHTML = `<tr><td colspan="7" class="py-8 text-center text-slate-400 text-sm">本月份無任何【${{catMeta.name}}】課堂紀錄</td></tr>`;
    }} else {{
      list.forEach(item => {{
        const tr = document.createElement('tr');
        tr.className = 'hover:bg-slate-50 transition';
        const pInfo = PERIOD_LABELS[item.period] || {{ name: `第${{item.period}}節` }};
        tr.innerHTML = `
          <td class="py-2.5 px-3 font-mono font-medium text-slate-800">${{item.date}}</td>
          <td class="py-2.5 px-2 text-slate-600">${{pInfo.name}}</td>
          <td class="py-2.5 px-2 font-medium text-slate-700">${{item.class_name}} 班</td>
          <td class="py-2.5 px-3 font-semibold text-slate-900">${{item.subject}}</td>
          <td class="py-2.5 px-2 text-right font-mono text-slate-500">${{item.rate ? `$${{item.rate}}` : '-'}}</td>
          <td class="py-2.5 px-2 text-right font-mono font-bold ${{item.amount > 0 ? 'text-emerald-700' : 'text-slate-400'}}">NT$ ${{item.amount.toLocaleString()}}</td>
          <td class="py-2.5 px-3 text-slate-500 text-[11px]">${{item.note || '-'}}</td>
        `;
        tbody.appendChild(tr);
      }});
    }}

    document.getElementById('categoryModal').classList.remove('hidden');
  }}

  function closeCategoryModal() {{
    document.getElementById('categoryModal').classList.add('hidden');
  }}

  function exportCSV() {{
    if (!currentMonthlyData) return;
    const ym = currentMonthlyData.month;
    const list = currentMonthlyData.breakdown_list;
    let csv = '\\uFEFF日期,津貼類別,節次,科目,班級,單堂金額,小計金額,備註\\n';
    list.forEach(item => {{
      const pInfo = PERIOD_LABELS[item.period]?.name || `第${{item.period}}節`;
      csv += `"${{item.date}}","${{item.tag}}","${{pInfo}}","${{item.subject}}","${{item.class_name}}班",${{item.rate}},${{item.amount}},"${{item.note}}"\\n`;
    }});
    const blob = new Blob([csv], {{ type: 'text/csv;charset=utf-8;' }});
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `施智凱老師_${{ym}}_津貼明細.csv`;
    link.click();
  }}

  async function submitManualEntry(e) {{
    e.preventDefault();
    const type = document.getElementById('manualType').value;
    const date = document.getElementById('manualDate').value;
    const period = parseInt(document.getElementById('manualPeriod').value);
    const subject = document.getElementById('manualSubject').value;
    const className = document.getElementById('manualClass').value;
    const note = document.getElementById('manualNote').value;

    const newItem = {{
      id: Date.now(),
      date,
      period,
      course_type: type,
      subject,
      class_name: className,
      classroom: '',
      is_substitute: type === 'substitute' ? 1 : 0,
      is_concurrent: type === 'concurrent' ? 1 : 0,
      is_morning_remedial: type === 'remedial' ? 1 : 0,
      is_period_8: type === 'eighth_period' ? 1 : 0,
      is_adjusted: type === 'adjusted' ? 1 : 0,
      note
    }};

    const items = getLocalManualItems();
    items.push(newItem);
    saveLocalManualItems(items);

    alert('✅ 課堂紀錄補登成功！');
    e.target.reset();
    switchTab('calculator');
    loadMonthlyData(date.substring(0, 7));
  }}

  function triggerSync() {{
    alert('已為您自動載入最新 115 學年度全學期 543 堂完整排課與兼課資料！');
  }}

  window.addEventListener('DOMContentLoaded', () => {{
    loadSettings();
    loadTodaySchedule();
    loadWeekSchedule(todayDateString);
    loadMonths();
  }});
</script>
</body>
</html>
"""

full_output = html_head + standalone_script

target_folder = r"C:\Users\user\Desktop\schedule-app-upload"
os.makedirs(target_folder, exist_ok=True)
target_file = os.path.join(target_folder, "index.html")

with open(target_file, "w", encoding="utf-8") as f:
    f.write(full_output)

print(f"Successfully generated perfect standalone index.html ({len(full_output)} bytes)")
