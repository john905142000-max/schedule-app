import sqlite3
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

conn = sqlite3.connect('schedule.db')
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

# 1. Fetch all courses
cursor.execute('SELECT * FROM courses ORDER BY date ASC, period ASC')
courses = [dict(r) for r in cursor.fetchall()]

# 2. Fetch default settings
cursor.execute('SELECT key, value FROM settings')
settings = {r['key']: r['value'] for r in cursor.fetchall()}

conn.close()

# Prepare clean JSON
courses_json = json.dumps(courses, ensure_ascii=False)
settings_json = json.dumps(settings, ensure_ascii=False)

print(f"Exported {len(courses)} courses, settings: {settings}")

# Read the base template
template_path = os.path.join('static', 'index.html')
with open(template_path, 'r', encoding='utf-8') as f:
    html = f.read()

# Replace the API calls with pure Client-side Local Data + localStorage
client_script = f"""
  <script>
    // Embedded Semester Courses Data (543 sessions)
    const EMBEDDED_COURSES = {courses_json};
    const DEFAULT_SETTINGS = {settings_json};

    const todayDateString = new Date().toISOString().split('T')[0];
    let currentViewingDate = '2026-09-21';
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

    const DAY_NAMES = {{ 1: '週一', 2: '週二', 3: '週三', 4: '週四', 5: '週五', 6: '週六', 7: '週日' }};

    function getSettings() {{
      const saved = localStorage.getItem('shih_schedule_settings');
      if (saved) {{
        try {{ return Object.assign({{}}, DEFAULT_SETTINGS, JSON.parse(saved)); }} catch(e) {{}}
      }}
      return Object.assign({{}}, DEFAULT_SETTINGS);
    }}

    function saveSettingsToStorage(s) {{
      localStorage.setItem('shih_schedule_settings', JSON.stringify(s));
    }}

    function getManualRecords() {{
      const saved = localStorage.getItem('shih_manual_records');
      if (saved) {{
        try {{ return JSON.parse(saved); }} catch(e) {{}}
      }}
      return [];
    }}

    function saveManualRecords(list) {{
      localStorage.setItem('shih_manual_records', JSON.stringify(list));
    }}

    function switchTab(tabId) {{
      ['schedule', 'calculator', 'manual', 'settings'].forEach(t => {{
        const view = document.getElementById(`view-${{t}}`);
        const tabBtn = document.getElementById(`tab-${{t}}`);
        if (t === tabId) {{
          view.classList.remove('hidden');
          tabBtn.className = 'py-3 border-b-2 border-blue-600 text-blue-600 flex items-center space-x-2 font-bold';
        }} else {{
          view.classList.add('hidden');
          tabBtn.className = 'py-3 border-b-2 border-transparent text-slate-500 hover:text-slate-800 flex items-center space-x-2';
        }}
      }});
      if (tabId === 'calculator') {{
        loadMonths();
      }} else if (tabId === 'manual') {{
        renderManualList();
      }}
    }}

    function loadSettings() {{
      const s = getSettings();
      document.getElementById('settingSubRate').value = s.substitute_rate || 455;
      document.getElementById('settingP8Rate').value = s.period_8_rate || 540;
      document.getElementById('settingRemedialRate').value = s.morning_remedial_rate || 455;
      document.getElementById('settingConcurrentRate').value = s.concurrent_rate || 455;
      document.getElementById('settingRemedialDays').value = s.morning_remedial_days || '1,3,4';
      document.getElementById('settingTeacherName').value = s.teacher_name || '施智凱';

      document.getElementById('badgeSubRate').innerText = `$${{s.substitute_rate || 455}}`;
      document.getElementById('badgeP8Rate').innerText = `$${{s.period_8_rate || 540}}`;
      document.getElementById('badgeRemedialRate').innerText = `$${{s.morning_remedial_rate || 455}}`;
      document.getElementById('badgeConcurrentRate').innerText = `$${{s.concurrent_rate || 455}}`;
      if (s.last_sync_time) {{
        document.getElementById('navLastSync').innerText = `最後同步：${{s.last_sync_time}}`;
      }}
    }}

    function saveSettings() {{
      const s = getSettings();
      s.substitute_rate = parseFloat(document.getElementById('settingSubRate').value) || 455;
      s.period_8_rate = parseFloat(document.getElementById('settingP8Rate').value) || 540;
      s.morning_remedial_rate = parseFloat(document.getElementById('settingRemedialRate').value) || 455;
      s.concurrent_rate = parseFloat(document.getElementById('settingConcurrentRate').value) || 455;
      s.morning_remedial_days = document.getElementById('settingRemedialDays').value || '1,3,4';
      s.teacher_name = document.getElementById('settingTeacherName').value || '施智凱';

      saveSettingsToStorage(s);
      alert('✅ 設定已成功儲存！');
      loadSettings();
      loadWeekSchedule(currentViewingDate);
      if (document.getElementById('selectMonth').value) {{
        loadMonthlyData(document.getElementById('selectMonth').value);
      }}
    }}

    function loadMonths() {{
      const select = document.getElementById('selectMonth');
      select.innerHTML = '';
      const months = ['2026-08', '2026-09', '2026-10', '2026-11', '2026-12', '2027-01'];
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

    function calculateMonthlyData(ym) {{
      const s = getSettings();
      const subRate = parseFloat(s.substitute_rate || 455);
      const p8Rate = parseFloat(s.period_8_rate || 540);
      const remRate = parseFloat(s.morning_remedial_rate || 455);
      const concRate = parseFloat(s.concurrent_rate || 455);

      const coursesThisMonth = EMBEDDED_COURSES.filter(c => c.date && c.date.startsWith(ym));
      const manualThisMonth = getManualRecords().filter(m => m.date && m.date.startsWith(ym));

      const remedialItems = [];
      const concurrentItems = [];
      const substituteItems = [];
      const period8Items = [];
      const adjustedItems = [];

      coursesThisMonth.forEach(c => {{
        const dObj = new Date(c.date);
        const dayOfWeek = dObj.getDay() === 0 ? 7 : dObj.getDay();
        const dayName = DAY_NAMES[dayOfWeek] || '';

        const isRem = Boolean(c.is_morning_remedial) || (c.period === 0 && (c.subject || '').includes('學習扶助'));
        const rawText = c.raw_text || '';
        const subject = c.subject || '';
        let isConc = Boolean(c.is_concurrent) || rawText.includes('(兼)') || subject.includes('(兼)') || rawText.includes('[兼]');
        const isSub = Boolean(c.is_substitute) || rawText.includes('[代]') || rawText.includes('代課');
        const isP8 = Boolean(c.is_period_8) || c.period === 8 || rawText.includes('理化(輔)');
        const isAdj = Boolean(c.is_adjusted) || rawText.includes('[調');

        const item = {{
          source: 'system',
          id: c.id,
          date: c.date,
          day_name: dayName,
          period: c.period,
          subject: c.subject,
          class_name: c.class_name,
          raw_text: c.raw_text,
          is_substitute: isSub,
          is_concurrent: isConc,
          is_adjusted: isAdj,
          adjust_note: c.adjust_note,
          is_period_8: isP8,
          is_morning_remedial: isRem,
          unit_price: 0,
          amount: 0,
          tag: '一般課'
        }};

        if (isRem) {{
          item.unit_price = remRate;
          item.amount = remRate;
          item.tag = '早自習扶助';
          remedialItems.push(item);
        }} else if (isConc) {{
          item.unit_price = concRate;
          item.amount = concRate;
          item.tag = '超時兼課';
          concurrentItems.push(item);
        }} else if (isSub) {{
          item.unit_price = subRate;
          item.amount = subRate;
          item.tag = '臨時代課';
          substituteItems.push(item);
        }} else if (isP8) {{
          item.unit_price = p8Rate;
          item.amount = p8Rate;
          item.tag = '第八節輔導';
          period8Items.push(item);
        }} else if (isAdj) {{
          item.tag = '調課異動';
          adjustedItems.push(item);
        }}
      }});

      manualThisMonth.forEach(m => {{
        const dObj = new Date(m.date);
        const dayOfWeek = dObj.getDay() === 0 ? 7 : dObj.getDay();
        const dayName = DAY_NAMES[dayOfWeek] || '';
        let amt = parseFloat(m.amount || 0);

        const item = {{
          source: 'manual',
          id: m.id,
          date: m.date,
          day_name: dayName,
          period: parseInt(m.period || 0),
          subject: m.subject,
          class_name: m.class_name,
          raw_text: `${{m.subject}} / ${{m.class_name}}`,
          is_substitute: m.record_type === 'substitute',
          is_concurrent: m.record_type === 'concurrent',
          is_adjusted: m.record_type === 'adjusted',
          adjust_note: m.note,
          is_period_8: m.record_type === 'period_8',
          is_morning_remedial: m.record_type === 'morning_remedial',
          unit_price: amt,
          amount: amt,
          tag: '手動'
        }};

        if (m.record_type === 'morning_remedial') {{
          if (!amt) amt = remRate;
          item.unit_price = remRate; item.amount = amt; item.tag = '手動扶助';
          remedialItems.push(item);
        }} else if (m.record_type === 'concurrent') {{
          if (!amt) amt = concRate;
          item.unit_price = concRate; item.amount = amt; item.tag = '手動兼課';
          concurrentItems.push(item);
        }} else if (m.record_type === 'substitute') {{
          if (!amt) amt = subRate;
          item.unit_price = subRate; item.amount = amt; item.tag = '手動代課';
          substituteItems.push(item);
        }} else if (m.record_type === 'period_8') {{
          if (!amt) amt = p8Rate;
          item.unit_price = p8Rate; item.amount = amt; item.tag = '手動第八節';
          period8Items.push(item);
        }} else if (m.record_type === 'adjusted') {{
          item.tag = '手動調課';
          adjustedItems.push(item);
        }}
      }});

      const remTotal = remedialItems.reduce((a, b) => a + b.amount, 0);
      const concTotal = concurrentItems.reduce((a, b) => a + b.amount, 0);
      const subTotal = substituteItems.reduce((a, b) => a + b.amount, 0);
      const p8Total = period8Items.reduce((a, b) => a + b.amount, 0);
      const totalAllowance = remTotal + concTotal + subTotal + p8Total;

      const breakdownList = [...remedialItems, ...concurrentItems, ...substituteItems, ...period8Items, ...adjustedItems];
      breakdownList.sort((a, b) => a.date.localeCompare(b.date) || a.period - b.period);

      return {{
        year_month: ym,
        rates: {{
          morning_remedial_rate: remRate,
          concurrent_rate: concRate,
          substitute_rate: subRate,
          period_8_rate: p8Rate
        }},
        summary: {{
          total_allowance: totalAllowance,
          morning_remedial_count: remedialItems.length,
          morning_remedial_total: remTotal,
          concurrent_count: concurrentItems.length,
          concurrent_total: concTotal,
          substitute_count: substituteItems.length,
          substitute_total: subTotal,
          period_8_count: period8Items.length,
          period_8_total: p8Total,
          adjusted_count: adjustedItems.length,
          total_classes: coursesThisMonth.length + manualThisMonth.length
        }},
        breakdown_list: breakdownList,
        remedial_items: remedialItems,
        concurrent_items: concurrentItems,
        substitute_items: substituteItems,
        period_8_items: period8Items,
        adjusted_items: adjustedItems
      }};
    }}

    function loadMonthlyData(ym) {{
      const d = calculateMonthlyData(ym);
      currentMonthlyData = d;

      document.getElementById('metricTotalAllowance').innerText = d.summary.total_allowance.toLocaleString();
      document.getElementById('metricTotalCount').innerText = d.breakdown_list.length;
      
      document.getElementById('metricRemedialTotal').innerText = d.summary.morning_remedial_total.toLocaleString();
      document.getElementById('metricRemedialCount').innerText = d.summary.morning_remedial_count;
      document.getElementById('pillCountRemedial').innerText = d.summary.morning_remedial_count;

      document.getElementById('metricConcurrentTotal').innerText = d.summary.concurrent_total.toLocaleString();
      document.getElementById('metricConcurrentCount').innerText = d.summary.concurrent_count;
      document.getElementById('pillCountConcurrent').innerText = d.summary.concurrent_count;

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
        tbody.innerHTML = `<tr><td colspan="8" class="py-8 text-center text-slate-400 text-sm">本月份此類別（${{catMeta.name}}）尚無紀錄</td></tr>`;
        return;
      }}

      list.forEach(item => {{
        const tr = document.createElement('tr');
        tr.className = 'hover:bg-slate-50 transition';

        let tagBadge = '<span class="px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-xs">一般</span>';
        if (item.tag.includes('扶助')) {{
          tagBadge = '<span class="px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-semibold text-xs">早自習扶助</span>';
        }} else if (item.tag.includes('兼課')) {{
          tagBadge = '<span class="px-2 py-0.5 rounded bg-indigo-100 text-indigo-800 font-semibold text-xs">超時兼課</span>';
        }} else if (item.tag.includes('代課')) {{
          tagBadge = '<span class="px-2 py-0.5 rounded bg-teal-100 text-teal-800 font-semibold text-xs">臨時代課</span>';
        }} else if (item.tag.includes('第八節')) {{
          tagBadge = '<span class="px-2 py-0.5 rounded bg-purple-100 text-purple-800 font-semibold text-xs">第八節輔導</span>';
        }} else if (item.tag.includes('調課')) {{
          tagBadge = '<span class="px-2 py-0.5 rounded bg-amber-100 text-amber-800 font-semibold text-xs">調課異動</span>';
        }}

        const periodText = item.period === 0 ? '早自習' : `第 ${{item.period}} 節`;

        tr.innerHTML = `
          <td class="py-3 px-4 font-semibold text-slate-900">${{item.date}} <span class="text-xs text-slate-500 font-normal">${{item.day_name}}</span></td>
          <td class="py-3 px-3 font-medium text-slate-700">${{periodText}}</td>
          <td class="py-3 px-3 font-medium text-slate-800">${{item.class_name}}</td>
          <td class="py-3 px-4 font-bold text-slate-800">${{item.subject}}</td>
          <td class="py-3 px-3">${{tagBadge}}</td>
          <td class="py-3 px-3 text-right text-slate-500">$${{item.unit_price}}</td>
          <td class="py-3 px-3 text-right font-extrabold text-blue-600">$${{item.amount}}</td>
          <td class="py-3 px-4 text-xs text-red-600 font-medium">${{item.adjust_note || '—'}}</td>
        `;
        tbody.appendChild(tr);
      }});
    }}

    function openCategoryModal(cat = 'all') {{
      if (!currentMonthlyData) return;
      const list = getFilteredList(cat);
      const meta = CATEGORY_META[cat] || CATEGORY_META.all;
      const ym = document.getElementById('selectMonth').value || '2026-09';

      document.getElementById('modalCategoryTitle').innerText = `${{meta.name}} 明細清單`;
      document.getElementById('modalMonthBadge').innerText = `${{ym}} 月份`;
      document.getElementById('modalCategorySubtitle').innerText = `共 ${{list.length}} 堂課堂明細`;
      document.getElementById('modalCategoryIcon').innerHTML = meta.icon;

      const totalAmt = list.reduce((acc, x) => acc + (x.amount || 0), 0);
      document.getElementById('modalStatCount').innerText = list.length;
      document.getElementById('modalStatTotal').innerText = `NT$ ${{totalAmt.toLocaleString()}} 元`;
      
      const rateVal = meta.rateKey && currentMonthlyData.rates ? currentMonthlyData.rates[meta.rateKey] : '—';
      document.getElementById('modalStatRate').innerText = rateVal ? `$${{rateVal}}` : '—';

      const tbody = document.getElementById('modalTableBody');
      tbody.innerHTML = '';

      if (list.length === 0) {{
        tbody.innerHTML = `<tr><td colspan="7" class="py-8 text-center text-slate-400 text-xs">本月（${{meta.name}}）尚無任何紀錄</td></tr>`;
      }} else {{
        list.forEach(item => {{
          const tr = document.createElement('tr');
          tr.className = 'hover:bg-slate-50';
          const periodText = item.period === 0 ? '早自修' : `第 ${{item.period}} 節`;
          tr.innerHTML = `
            <td class="py-2.5 px-3 font-medium text-slate-900">${{item.date}} (${{item.day_name}})</td>
            <td class="py-2.5 px-2 text-slate-600">${{periodText}}</td>
            <td class="py-2.5 px-2 text-slate-800 font-medium">${{item.class_name}}班</td>
            <td class="py-2.5 px-3 font-bold text-slate-800">${{item.subject}}</td>
            <td class="py-2.5 px-2 text-right text-slate-500">$${{item.unit_price}}</td>
            <td class="py-2.5 px-2 text-right font-bold text-blue-600">$${{item.amount}}</td>
            <td class="py-2.5 px-3 text-red-600">${{item.adjust_note || '—'}}</td>
          `;
          tbody.appendChild(tr);
        }});
      }}

      document.getElementById('categoryModal').classList.remove('hidden');
    }}

    function closeCategoryModal() {{
      document.getElementById('categoryModal').classList.add('hidden');
    }}

    function loadTodaySchedule() {{
      const today = todayDateString;
      document.getElementById('todayDateText').innerText = today;
      
      const container = document.getElementById('todayClassesContainer');
      container.innerHTML = '';
      
      const todayCourses = EMBEDDED_COURSES.filter(c => c.date === today);
      if (todayCourses.length === 0) {{
        container.innerHTML = `<div class="col-span-full py-4 text-center text-blue-200 text-sm"><i class="fa-regular fa-face-smile mr-1.5"></i> 今日無排定課程，可以好好備課或休息！</div>`;
        document.getElementById('todayClassCount').innerText = '今日無課程';
        return;
      }}

      document.getElementById('todayClassCount').innerText = `今日共 ${{todayCourses.length}} 堂課`;
      todayCourses.forEach(c => {{
        let badge = '';
        let cardBg = 'bg-white/10 hover:bg-white/20';
        if (c.is_morning_remedial) {{
          badge = `<span class="px-1.5 py-0.5 rounded bg-emerald-400 text-emerald-950 text-[10px] font-bold">早自修扶助</span>`;
          cardBg = 'bg-emerald-500/20 border border-emerald-300/30';
        }} else if (c.is_concurrent) {{
          badge = `<span class="px-1.5 py-0.5 rounded bg-indigo-400 text-indigo-950 text-[10px] font-bold">超時兼課</span>`;
          cardBg = 'bg-indigo-500/20 border border-indigo-300/30';
        }} else if (c.is_adjusted) {{
          badge = `<span class="px-1.5 py-0.5 rounded bg-amber-400 text-amber-950 text-[10px] font-bold">調課</span>`;
          cardBg = 'bg-amber-500/20 border border-amber-300/30';
        }} else if (c.is_substitute) {{
          badge = `<span class="px-1.5 py-0.5 rounded bg-teal-400 text-teal-950 text-[10px] font-bold">代課</span>`;
          cardBg = 'bg-teal-500/20 border border-teal-300/30';
        }} else if (c.is_period_8) {{
          badge = `<span class="px-1.5 py-0.5 rounded bg-purple-400 text-purple-950 text-[10px] font-bold">第8節</span>`;
          cardBg = 'bg-purple-500/20 border border-purple-300/30';
        }}

        const card = document.createElement('div');
        card.className = `${{cardBg}} p-3 rounded-xl backdrop-blur-sm transition flex items-center justify-between`;
        card.innerHTML = `
          <div>
            <div class="text-xs font-semibold text-blue-200">${{PERIOD_LABELS[c.period].name}} <span class="text-[10px] text-blue-300 font-normal">(${{PERIOD_LABELS[c.period].time}})</span></div>
            <div class="text-base font-bold text-white mt-0.5">${{c.subject}} <span class="text-sm font-medium text-blue-200">(${{c.class_name}}班)</span></div>
            ${{c.adjust_note ? `<div class="text-[11px] text-amber-300 mt-1">${{c.adjust_note}}</div>` : ''}}
          </div>
          <div>${{badge}}</div>
        `;
        container.appendChild(card);
      }});
    }}

    function loadWeekSchedule(targetDate) {{
      currentViewingDate = targetDate;
      // Find courses for week matching targetDate
      let refCourse = EMBEDDED_COURSES.find(c => c.date === targetDate);
      if (!refCourse) {{
        refCourse = EMBEDDED_COURSES[0];
      }}
      const weekStr = refCourse.week_str;
      const weekNum = refCourse.week_num;

      const weekCourses = EMBEDDED_COURSES.filter(c => c.week_str === weekStr);
      const dayDates = {{}};
      weekCourses.forEach(c => {{ if (c.day && c.date) dayDates[c.day] = c.date; }});

      document.getElementById('currentWeekTitle').innerHTML = `
        <span>${{weekNum || '當週'}} 課表</span>
        <span class="text-xs font-normal text-slate-400">(${{dayDates[1] || ''}} ~ ${{dayDates[5] || ''}})</span>
      `;

      for (let d = 1; d <= 5; d++) {{
        const dStr = dayDates[d] || '';
        const mmdd = dStr ? dStr.substring(5) : '';
        const dayName = ['週一', '週二', '週三', '週四', '週五'][d - 1];
        document.getElementById(`th-day-${{d}}`).innerHTML = `${{dayName}} <span class="text-[11px] font-normal text-slate-400">(${{mmdd}})</span>`;
      }}

      const tbody = document.getElementById('scheduleGridBody');
      tbody.innerHTML = '';

      const grid = {{}};
      for (let p = 0; p <= 8; p++) {{
        grid[p] = {{}};
        for (let d = 1; d <= 5; d++) grid[p][d] = null;
      }}
      weekCourses.forEach(c => {{
        if (grid[c.period]) grid[c.period][c.day] = c;
      }});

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
          const cell = grid[p][d];
          if (cell) {{
            let bg = 'bg-blue-50 border-blue-200 text-blue-900';
            let badge = '';
            if (cell.is_morning_remedial) {{
              bg = 'bg-emerald-50 border-emerald-300 text-emerald-950';
              badge = `<span class="px-1.5 py-0.5 rounded bg-emerald-200 text-emerald-900 text-[10px] font-bold block mb-1">早自習扶助 ($455)</span>`;
            }} else if (cell.is_concurrent) {{
              bg = 'bg-indigo-50 border-indigo-300 text-indigo-950';
              badge = `<span class="px-1.5 py-0.5 rounded bg-indigo-200 text-indigo-900 text-[10px] font-bold block mb-1">超時兼課 ($455)</span>`;
            }} else if (cell.is_adjusted) {{
              bg = 'bg-amber-50 border-amber-300 text-amber-950';
              badge = `<span class="px-1.5 py-0.5 rounded bg-amber-200 text-amber-900 text-[10px] font-bold block mb-1">調課</span>`;
            }} else if (cell.is_substitute) {{
              bg = 'bg-teal-50 border-teal-300 text-teal-950';
              badge = `<span class="px-1.5 py-0.5 rounded bg-teal-200 text-teal-900 text-[10px] font-bold block mb-1">代課 ($455)</span>`;
            }} else if (cell.is_period_8) {{
              bg = 'bg-purple-50 border-purple-300 text-purple-950';
              badge = `<span class="px-1.5 py-0.5 rounded bg-purple-200 text-purple-900 text-[10px] font-bold block mb-1">第8節 ($540)</span>`;
            }}

            rowHtml += `
              <td class="p-2 border-r border-slate-100">
                <div class="cell-card rounded-xl border p-2.5 ${{bg}} text-left">
                  ${{badge}}
                  <div class="font-bold text-sm leading-tight">${{cell.subject}}</div>
                  <div class="text-xs opacity-80 mt-1 font-medium"><i class="fa-solid fa-users text-[10px] mr-1"></i>${{cell.class_name}} 班</div>
                  ${{cell.adjust_note ? `<div class="text-[11px] text-red-600 font-medium mt-1">${{cell.adjust_note}}</div>` : ''}}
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
      const allDates = Array.from(new Set(EMBEDDED_COURSES.map(c => c.date).filter(Boolean))).sort();
      const currIdx = allDates.indexOf(currentViewingDate);
      if (direction === 'prev') {{
        const newDate = allDates[Math.max(0, currIdx - 7)];
        if (newDate) loadWeekSchedule(newDate);
      }} else if (direction === 'next') {{
        const newDate = allDates[Math.min(allDates.length - 1, currIdx + 7)];
        if (newDate) loadWeekSchedule(newDate);
      }}
    }}

    function autoFillManualAmount() {{
      const type = document.getElementById('manType').value;
      const amtInput = document.getElementById('manAmount');
      const s = getSettings();
      if (type === 'morning_remedial') amtInput.value = s.morning_remedial_rate || 455;
      else if (type === 'concurrent') amtInput.value = s.concurrent_rate || 455;
      else if (type === 'substitute') amtInput.value = s.substitute_rate || 455;
      else if (type === 'period_8') amtInput.value = s.period_8_rate || 540;
      else if (type === 'adjusted') amtInput.value = 0;
    }}

    function submitManualRecord() {{
      const date = document.getElementById('manDate').value;
      const period = document.getElementById('manPeriod').value;
      const class_name = document.getElementById('manClass').value;
      const subject = document.getElementById('manSubject').value;
      const record_type = document.getElementById('manType').value;
      const amount = parseFloat(document.getElementById('manAmount').value) || 0;
      const note = document.getElementById('manNote').value;

      if (!date || !subject) {{
        alert('請填寫上課日期與科目！');
        return;
      }}

      const records = getManualRecords();
      records.push({{
        id: Date.now(),
        date,
        period,
        class_name,
        subject,
        record_type,
        amount,
        note
      }});
      saveManualRecords(records);

      alert('✅ 課堂紀錄已成功新增至對帳單！');
      document.getElementById('manSubject').value = '';
      document.getElementById('manNote').value = '';
      renderManualList();
      if (document.getElementById('selectMonth').value) {{
        loadMonthlyData(document.getElementById('selectMonth').value);
      }}
    }}

    function renderManualList() {{
      const records = getManualRecords();
      const tbody = document.getElementById('manualEntriesList');
      tbody.innerHTML = '';
      if (records.length === 0) {{
        tbody.innerHTML = '<tr><td colspan="6" class="py-4 text-center text-slate-400 text-xs">尚無手動補登項目</td></tr>';
        return;
      }}
      records.forEach((r, idx) => {{
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td class="py-2 px-2">${{r.date}}</td>
          <td class="py-2">${{r.period == 0 ? '早自修' : '第 ' + r.period + ' 節'}}</td>
          <td class="py-2">${{r.subject}} (${{r.class_name}}班)</td>
          <td class="py-2">${{r.record_type}}</td>
          <td class="py-2 font-bold text-blue-600">$${{r.amount}}</td>
          <td class="py-2 flex items-center justify-between">
            <span>${{r.note || '—'}}</span>
            <button onclick="deleteManualRecord(${{r.id}})" class="text-red-500 hover:text-red-700 ml-2"><i class="fa-solid fa-trash"></i></button>
          </td>
        `;
        tbody.appendChild(tr);
      }});
    }}

    function deleteManualRecord(id) {{
      if (!confirm('確定要刪除此筆補登紀錄嗎？')) return;
      let records = getManualRecords();
      records = records.filter(r => r.id !== id);
      saveManualRecords(records);
      renderManualList();
      if (document.getElementById('selectMonth').value) {{
        loadMonthlyData(document.getElementById('selectMonth').value);
      }}
    }}

    function exportCSV() {{
      const ym = document.getElementById('selectMonth').value || '2026-09';
      const calc = calculateMonthlyData(ym);
      let csvContent = '\ufeff施智凱老師 - 課堂津貼與調代課對帳單,月份：' + ym + '\\n\\n';
      csvContent += '【月度統計摘要】\\n';
      csvContent += `預估津貼總額,${{calc.summary.total_allowance}} 元\\n`;
      csvContent += `早自習學習扶助堂數,${{calc.summary.morning_remedial_count}} 堂,單價,${{calc.rates.morning_remedial_rate}} 元,扶助金總額,${{calc.summary.morning_remedial_total}} 元\\n`;
      csvContent += `超時兼課總堂數,${{calc.summary.concurrent_count}} 堂,單價,${{calc.rates.concurrent_rate}} 元,兼課總金額,${{calc.summary.concurrent_total}} 元\\n`;
      csvContent += `代課總堂數,${{calc.summary.substitute_count}} 堂,單價,${{calc.rates.substitute_rate}} 元,代課總金額,${{calc.summary.substitute_total}} 元\\n`;
      csvContent += `第八節總堂數,${{calc.summary.period_8_count}} 堂,單價,${{calc.rates.period_8_rate}} 元,第八節總金額,${{calc.summary.period_8_total}} 元\\n`;
      csvContent += `調課總次數,${{calc.summary.adjusted_count}} 次\\n\\n`;
      csvContent += '【對帳明細列表】\\n日期,星期,節次,班級,科目/課堂內容,類型,單價,金額,調課/備註說明\\n';

      calc.breakdown_list.forEach(item => {{
        const periodStr = item.period === 0 ? '早自習' : `第 ${{item.period}} 節`;
        csvContent += `"${{item.date}}","${{item.day_name}}","${{periodStr}}","${{item.class_name}}","${{item.subject}}","${{item.tag}}",${{item.unit_price}},${{item.amount}},"${{item.adjust_note || ''}}"\\n`;
      }});

      const blob = new Blob([csvContent], {{ type: 'text/csv;charset=utf-8;' }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `Schedule_${{ym}}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    }}

    function triggerSync() {{
      alert('💡 雲端靜態版已預載全學期 543 堂完整課表！若需重新向校網即時抓取，請使用電腦版捷徑點擊同步。');
    }}

    function openMobileModal() {{
      document.getElementById('mobileModal').classList.remove('hidden');
    }}

    function closeMobileModal() {{
      document.getElementById('mobileModal').classList.add('hidden');
    }}

    function copyMobileUrl() {{
      const input = document.getElementById('mobileUrlInput');
      input.select();
      navigator.clipboard.writeText(input.value);
      alert('已複製網址：' + input.value);
    }}

    window.addEventListener('DOMContentLoaded', () => {{
      document.getElementById('manDate').value = todayDateString;
      document.getElementById('mobileUrlInput').value = window.location.href;
      document.getElementById('qrCodeImg').src = `https://api.qrserver.com/v1/create-qr-code/?size=220x220&data=${{encodeURIComponent(window.location.href)}}`;
      loadSettings();
      loadTodaySchedule();
      loadWeekSchedule(currentViewingDate);
      loadMonths();
    }});
  </script>
