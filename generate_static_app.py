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

courses_json = json.dumps(courses, ensure_ascii=False)
settings_json = json.dumps(settings, ensure_ascii=False)

# Read static/index.html up to the <script> tag
with open(os.path.join('static', 'index.html'), 'r', encoding='utf-8') as f:
    html_content = f.read()

# Find <script> section and replace with standalone JS
script_start = html_content.find('<script>')
html_head_and_body = html_content[:script_start]

standalone_js = """<script>
  // Embedded Semester Courses Data (543 sessions)
  const EMBEDDED_COURSES = """ + courses_json + """;
  const DEFAULT_SETTINGS = """ + settings_json + """;

  // LocalStorage keys
  const LS_SETTINGS_KEY = 'ssjh_schedule_settings';
  const LS_MANUAL_ITEMS_KEY = 'ssjh_schedule_manual_items';

  function getLocalSettings() {
    try {
      const saved = localStorage.getItem(LS_SETTINGS_KEY);
      if (saved) return JSON.parse(saved);
    } catch(e){}
    return { ...DEFAULT_SETTINGS };
  }

  function saveLocalSettings(st) {
    localStorage.setItem(LS_SETTINGS_KEY, JSON.stringify(st));
  }

  function getLocalManualItems() {
    try {
      const saved = localStorage.getItem(LS_MANUAL_ITEMS_KEY);
      if (saved) return JSON.parse(saved);
    } catch(e){}
    return [];
  }

  function saveLocalManualItems(items) {
    localStorage.setItem(LS_MANUAL_ITEMS_KEY, JSON.stringify(items));
  }

  let allCourses = [...EMBEDDED_COURSES];
  let currentViewingDate = '2026-09-21';
  let currentMonthlyData = null;
  let currentCategoryFilter = 'all';

  const PERIOD_LABELS = {
    0: { name: '早自習', time: '07:30~08:00' },
    1: { name: '第 1 節', time: '08:20~09:05' },
    2: { name: '第 2 節', time: '09:15~10:00' },
    3: { name: '第 3 節', time: '10:10~10:55' },
    4: { name: '第 4 節', time: '11:05~11:50' },
    5: { name: '第 5 節', time: '13:10~13:55' },
    6: { name: '第 6 節', time: '14:05~14:50' },
    7: { name: '第 7 節', time: '15:05~15:50' },
    8: { name: '第 8 節', time: '16:00~16:45' }
  };

  const CATEGORY_META = {
    all: { name: '全部明細', icon: '<i class="fa-solid fa-list-check"></i>', color: 'blue', rateKey: null },
    remedial: { name: '早自修學習扶助', icon: '<i class="fa-solid fa-sun"></i>', color: 'emerald', rateKey: 'morning_remedial_rate' },
    concurrent: { name: '超時兼課 (兼)', icon: '<i class="fa-solid fa-book-open"></i>', color: 'indigo', rateKey: 'concurrent_rate' },
    substitute: { name: '臨時代課', icon: '<i class="fa-solid fa-user-clock"></i>', color: 'amber', rateKey: 'substitute_rate' },
    eighth: { name: '第八節課後輔導', icon: '<i class="fa-solid fa-moon"></i>', color: 'purple', rateKey: 'eighth_period_rate' },
    adjusted: { name: '課務調動 / 調課', icon: '<i class="fa-solid fa-shuffle"></i>', color: 'slate', rateKey: null }
  };

  function switchTab(tabId) {
    const tabs = ['schedule', 'calculator', 'manual', 'settings'];
    tabs.forEach(t => {
      const view = document.getElementById('view-' + t);
      const btn = document.getElementById('tab-' + t);
      if (t === tabId) {
        if (view) view.classList.remove('hidden');
        if (btn) {
          btn.className = 'py-3 border-b-2 border-blue-600 text-blue-600 flex items-center space-x-2 font-bold';
        }
      } else {
        if (view) view.classList.add('hidden');
        if (btn) {
          btn.className = 'py-3 border-b-2 border-transparent text-slate-500 hover:text-slate-800 flex items-center space-x-2';
        }
      }
    });

    if (tabId === 'schedule') loadSchedule(currentViewingDate);
    if (tabId === 'calculator') loadMonthlyAllowance();
    if (tabId === 'settings') loadSettingsUI();
  }

  function getMonday(d) {
    d = new Date(d);
    const day = d.getDay();
    const diff = d.getDate() - day + (day === 0 ? -6 : 1);
    return new Date(d.setDate(diff));
  }

  function formatDate(d) {
    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
  }

  function getCombinedCourses() {
    const manual = getLocalManualItems();
    return [...EMBEDDED_COURSES, ...manual];
  }

  function calculateAllowance(year, month) {
    const st = getLocalSettings();
    const remRate = parseInt(st.morning_remedial_rate || 455);
    const conRate = parseInt(st.concurrent_rate || 455);
    const subRate = parseInt(st.substitute_rate || 455);
    const eigRate = parseInt(st.eighth_period_rate || 540);

    const targetPrefix = `${year}-${String(month).padStart(2, '0')}`;
    const all = getCombinedCourses();
    const monthCourses = all.filter(c => c.date && c.date.startsWith(targetPrefix));

    const remedial_items = [];
    const concurrent_items = [];
    const substitute_items = [];
    const eighth_items = [];
    const adjusted_items = [];

    monthCourses.forEach(c => {
      const type = c.course_type;
      const isCon = c.is_concurrent === 1 || (c.subject && (c.subject.includes('(兼)') || c.subject.includes('[兼]')));

      if (type === 'remedial' || (c.period === 0 && !isCon)) {
        remedial_items.push(c);
      } else if (isCon) {
        concurrent_items.push(c);
      } else if (type === 'substitute' || c.is_substitute === 1) {
        substitute_items.push(c);
      } else if (type === 'eighth_period' || c.period === 8) {
        eighth_items.push(c);
      } else if (type === 'adjusted') {
        adjusted_items.push(c);
      }
    });

    const remTotal = remedial_items.length * remRate;
    const conTotal = concurrent_items.length * conRate;
    const subTotal = substitute_items.length * subRate;
    const eigTotal = eighth_items.length * eigRate;
    const grandTotal = remTotal + conTotal + subTotal + eigTotal;

    return {
      year,
      month,
      rates: {
        morning_remedial: remRate,
        concurrent: conRate,
        substitute: subRate,
        eighth_period: eigRate
      },
      counts: {
        remedial: remedial_items.length,
        concurrent: concurrent_items.length,
        substitute: substitute_items.length,
        eighth_period: eighth_items.length,
        adjusted: adjusted_items.length
      },
      totals: {
        remedial: remTotal,
        concurrent: conTotal,
        substitute: subTotal,
        eighth_period: eigTotal,
        grand_total: grandTotal
      },
      items: {
        remedial: remedial_items,
        concurrent: concurrent_items,
        substitute: substitute_items,
        eighth_period: eighth_items,
        adjusted: adjusted_items
      }
    };
  }

  function loadSchedule(dateStr) {
    currentViewingDate = dateStr;
    const target = new Date(dateStr);
    const monday = getMonday(target);
    const weekDays = [];
    for (let i = 0; i < 5; i++) {
      const d = new Date(monday);
      d.setDate(monday.getDate() + i);
      weekDays.push(formatDate(d));
    }

    const weekTitleEl = document.getElementById('currentWeekTitle');
    if (weekTitleEl) {
      weekTitleEl.innerHTML = `<i class="fa-regular fa-calendar-check text-blue-600"></i><span>${weekDays[0]} ~ ${weekDays[4]} 課表</span>`;
    }

    const all = getCombinedCourses();
    const weekCourses = all.filter(c => weekDays.includes(c.date));

    // Render Weekly Grid
    const thead = document.getElementById('scheduleTableHead');
    if (thead) {
      const dayNames = ['週一', '週二', '週三', '週四', '週五'];
      let ths = '<th class="p-3 text-center w-24 bg-slate-100 font-bold border-r border-slate-200">節次 / 時間</th>';
      weekDays.forEach((d, idx) => {
        const isToday = (d === '2026-09-21');
        ths += `<th class="p-3 text-center ${isToday ? 'bg-blue-100 text-blue-800 font-extrabold' : 'bg-slate-50 font-bold'} border-r border-slate-200">
          <div>${dayNames[idx]}</div>
          <div class="text-xs font-normal text-slate-500">${d.substring(5)}</div>
        </th>`;
      });
      thead.innerHTML = `<tr>${ths}</tr>`;
    }

    const tbody = document.getElementById('scheduleTableBody');
    if (tbody) {
      let rows = '';
      for (let p = 0; p <= 8; p++) {
        const pInfo = PERIOD_LABELS[p];
        let rowHtml = `<tr class="border-b border-slate-200 hover:bg-slate-50/50">
          <td class="p-2 text-center bg-slate-50 border-r border-slate-200">
            <div class="font-bold text-xs text-slate-700">${pInfo.name}</div>
            <div class="text-[10px] text-slate-400 mt-0.5">${pInfo.time}</div>
          </td>`;

        weekDays.forEach(d => {
          const matched = weekCourses.filter(c => c.date === d && c.period === p);
          let cellInner = '';
          if (matched.length > 0) {
            matched.forEach(c => {
              const isCon = c.is_concurrent === 1 || (c.subject && (c.subject.includes('(兼)') || c.subject.includes('[兼]')));
              let badgeColor = 'bg-blue-50 border-blue-200 text-blue-900';
              let badgeTag = '';

              if (p === 0 || c.course_type === 'remedial') {
                badgeColor = 'bg-emerald-50 border-emerald-300 text-emerald-900';
                badgeTag = '<span class="text-[10px] bg-emerald-600 text-white px-1.5 py-0.2 rounded font-bold mr-1">扶助</span>';
              } else if (isCon) {
                badgeColor = 'bg-indigo-50 border-indigo-300 text-indigo-900';
                badgeTag = '<span class="text-[10px] bg-indigo-600 text-white px-1.5 py-0.2 rounded font-bold mr-1">兼課</span>';
              } else if (c.course_type === 'substitute' || c.is_substitute === 1) {
                badgeColor = 'bg-amber-50 border-amber-300 text-amber-900';
                badgeTag = '<span class="text-[10px] bg-amber-600 text-white px-1.5 py-0.2 rounded font-bold mr-1">代課</span>';
              } else if (p === 8 || c.course_type === 'eighth_period') {
                badgeColor = 'bg-purple-50 border-purple-300 text-purple-900';
                badgeTag = '<span class="text-[10px] bg-purple-600 text-white px-1.5 py-0.2 rounded font-bold mr-1">第8節</span>';
              }

              cellInner += `
                <div class="p-2 rounded-xl border ${badgeColor} shadow-sm cell-card text-left mb-1.5">
                  <div class="flex items-center justify-between">
                    <span class="font-bold text-xs truncate">${badgeTag}${c.subject || '課程'}</span>
                  </div>
                  <div class="flex items-center justify-between text-[11px] text-slate-500 mt-1">
                    <span class="font-semibold text-slate-700"><i class="fa-solid fa-users text-[9px] mr-1"></i>${c.class_name || ''}</span>
                    <span>${c.classroom || ''}</span>
                  </div>
                </div>`;
            });
          } else {
            cellInner = `<div class="h-12 flex items-center justify-center text-[11px] text-slate-300 font-light">無課</div>`;
          }

          rowHtml += `<td class="p-1.5 border-r border-slate-200 align-top">${cellInner}</td>`;
        });

        rowHtml += `</tr>`;
        rows += rowHtml;
      }
      tbody.innerHTML = rows;
    }

    // Today's classes
    const todayTarget = dateStr;
    const todayList = all.filter(c => c.date === todayTarget).sort((a,b) => a.period - b.period);
    const todayCountEl = document.getElementById('todayClassCount');
    if (todayCountEl) todayCountEl.textContent = `共 ${todayList.length} 堂課`;
    const todayDateText = document.getElementById('todayDateText');
    if (todayDateText) todayDateText.textContent = todayTarget;

    const todayContainer = document.getElementById('todayClassesContainer');
    if (todayContainer) {
      if (todayList.length === 0) {
        todayContainer.innerHTML = '<div class="col-span-full text-center py-3 text-blue-200 text-sm">今日無排定課程</div>';
      } else {
        todayContainer.innerHTML = todayList.map(c => {
          const pInfo = PERIOD_LABELS[c.period] || { name: `第${c.period}節`, time: '' };
          return `
            <div class="bg-white/10 backdrop-blur-md rounded-xl p-3 border border-white/20">
              <div class="flex items-center justify-between text-xs text-blue-200">
                <span class="font-bold text-white">${pInfo.name}</span>
                <span>${pInfo.time}</span>
              </div>
              <div class="mt-1.5 font-bold text-sm text-white">${c.subject}</div>
              <div class="mt-1 text-xs text-blue-100 flex justify-between">
                <span>班級：${c.class_name || '--'}</span>
                <span>${c.classroom || ''}</span>
              </div>
            </div>`;
        }).join('');
      }
    }
  }

  function navigateWeek(direction) {
    const cur = new Date(currentViewingDate);
    const offset = (direction === 'prev' ? -7 : 7);
    cur.setDate(cur.getDate() + offset);
    loadSchedule(formatDate(cur));
  }

  function goToToday() {
    loadSchedule('2026-09-21');
  }

  function loadMonthlyAllowance() {
    const year = parseInt(document.getElementById('selectYear')?.value || 2026);
    const month = parseInt(document.getElementById('selectMonth')?.value || 9);

    const data = calculateAllowance(year, month);
    currentMonthlyData = data;

    // Update Summary Header
    document.getElementById('totalAllowanceAmount').textContent = `NT$ ${data.totals.grand_total.toLocaleString()} 元`;
    document.getElementById('monthlyTitleText').textContent = `${data.year} 年 ${data.month} 月 應領總津貼`;

    // Update Cards
    document.getElementById('remedialCount').textContent = `${data.counts.remedial} 堂`;
    document.getElementById('remedialTotal').textContent = `NT$ ${data.totals.remedial.toLocaleString()}`;
    document.getElementById('remedialRateBadge').textContent = `$${data.rates.morning_remedial}/堂`;

    document.getElementById('concurrentCount').textContent = `${data.counts.concurrent} 堂`;
    document.getElementById('concurrentTotal').textContent = `NT$ ${data.totals.concurrent.toLocaleString()}`;
    document.getElementById('concurrentRateBadge').textContent = `$${data.rates.concurrent}/堂`;

    document.getElementById('substituteCount').textContent = `${data.counts.substitute} 堂`;
    document.getElementById('substituteTotal').textContent = `NT$ ${data.totals.substitute.toLocaleString()}`;
    document.getElementById('substituteRateBadge').textContent = `$${data.rates.substitute}/堂`;

    document.getElementById('eighthCount').textContent = `${data.counts.eighth_period} 堂`;
    document.getElementById('eighthTotal').textContent = `NT$ ${data.totals.eighth_period.toLocaleString()}`;
    document.getElementById('eighthRateBadge').textContent = `$${data.rates.eighth_period}/堂`;

    document.getElementById('adjustedCount').textContent = `${data.counts.adjusted} 次`;
    document.getElementById('adjustedRateBadge').textContent = `互調不扣`;

    // Filter pills count
    const pAll = document.getElementById('pill-count-all');
    if (pAll) pAll.textContent = (data.counts.remedial + data.counts.concurrent + data.counts.substitute + data.counts.eighth_period + data.counts.adjusted);
    const pRem = document.getElementById('pill-count-remedial');
    if (pRem) pRem.textContent = data.counts.remedial;
    const pCon = document.getElementById('pill-count-concurrent');
    if (pCon) pCon.textContent = data.counts.concurrent;
    const pSub = document.getElementById('pill-count-substitute');
    if (pSub) pSub.textContent = data.counts.substitute;
    const pEig = document.getElementById('pill-count-eighth');
    if (pEig) pEig.textContent = data.counts.eighth_period;
    const pAdj = document.getElementById('pill-count-adjusted');
    if (pAdj) pAdj.textContent = data.counts.adjusted;

    renderAllowanceTable();
  }

  function setCategoryFilter(cat) {
    currentCategoryFilter = cat;
    ['all', 'remedial', 'concurrent', 'substitute', 'eighth', 'adjusted'].forEach(c => {
      const btn = document.getElementById(`filter-pill-${c}`);
      if (btn) {
        if (c === cat) {
          btn.className = 'px-3 py-1.5 rounded-lg text-xs font-bold transition flex items-center space-x-1.5 shadow-sm bg-blue-600 text-white';
        } else {
          btn.className = 'px-3 py-1.5 rounded-lg text-xs font-bold transition flex items-center space-x-1.5 bg-slate-100 text-slate-600 hover:bg-slate-200';
        }
      }
    });
    renderAllowanceTable();
  }

  function renderAllowanceTable() {
    if (!currentMonthlyData) return;
    const tbody = document.getElementById('allowanceDetailsTbody');
    if (!tbody) return;

    let itemsToDisplay = [];
    const cat = currentCategoryFilter;

    if (cat === 'all') {
      itemsToDisplay = [
        ...currentMonthlyData.items.remedial.map(i => ({...i, catKey: 'remedial', catName: '學習扶助', rate: currentMonthlyData.rates.morning_remedial, badge: 'bg-emerald-100 text-emerald-800'})),
        ...currentMonthlyData.items.concurrent.map(i => ({...i, catKey: 'concurrent', catName: '超時兼課', rate: currentMonthlyData.rates.concurrent, badge: 'bg-indigo-100 text-indigo-800'})),
        ...currentMonthlyData.items.substitute.map(i => ({...i, catKey: 'substitute', catName: '臨時代課', rate: currentMonthlyData.rates.substitute, badge: 'bg-amber-100 text-amber-800'})),
        ...currentMonthlyData.items.eighth_period.map(i => ({...i, catKey: 'eighth', catName: '第八節', rate: currentMonthlyData.rates.eighth_period, badge: 'bg-purple-100 text-purple-800'})),
        ...currentMonthlyData.items.adjusted.map(i => ({...i, catKey: 'adjusted', catName: '調課', rate: 0, badge: 'bg-slate-100 text-slate-700'}))
      ];
    } else {
      const keyMap = {
        remedial: { name: '學習扶助', rate: currentMonthlyData.rates.morning_remedial, badge: 'bg-emerald-100 text-emerald-800', list: currentMonthlyData.items.remedial },
        concurrent: { name: '超時兼課', rate: currentMonthlyData.rates.concurrent, badge: 'bg-indigo-100 text-indigo-800', list: currentMonthlyData.items.concurrent },
        substitute: { name: '臨時代課', rate: currentMonthlyData.rates.substitute, badge: 'bg-amber-100 text-amber-800', list: currentMonthlyData.items.substitute },
        eighth: { name: '第八節', rate: currentMonthlyData.rates.eighth_period, badge: 'bg-purple-100 text-purple-800', list: currentMonthlyData.items.eighth_period },
        adjusted: { name: '調課', rate: 0, badge: 'bg-slate-100 text-slate-700', list: currentMonthlyData.items.adjusted }
      };
      const info = keyMap[cat];
      if (info) {
        itemsToDisplay = info.list.map(i => ({...i, catKey: cat, catName: info.name, rate: info.rate, badge: info.badge}));
      }
    }

    itemsToDisplay.sort((a,b) => (a.date === b.date ? a.period - b.period : a.date.localeCompare(b.date)));

    const banner = document.getElementById('filterSubtotalBanner');
    if (banner) {
      if (cat === 'all') {
        banner.classList.add('hidden');
      } else {
        banner.classList.remove('hidden');
        const count = itemsToDisplay.length;
        const total = itemsToDisplay.reduce((sum, x) => sum + (x.rate || 0), 0);
        document.getElementById('filterSubtotalTitle').textContent = `${CATEGORY_META[cat].name} - 篩選結果`;
        document.getElementById('filterSubtotalCount').textContent = `${count} 筆`;
        document.getElementById('filterSubtotalAmount').textContent = `NT$ ${total.toLocaleString()} 元`;
      }
    }

    if (itemsToDisplay.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" class="p-6 text-center text-slate-400 text-sm">此分類在該月份無任何明細紀錄</td></tr>`;
      return;
    }

    tbody.innerHTML = itemsToDisplay.map((item, idx) => {
      const pLabel = PERIOD_LABELS[item.period]?.name || `第${item.period}節`;
      return `
        <tr class="hover:bg-slate-50 transition border-b border-slate-100 text-xs">
          <td class="p-3 text-slate-400 font-mono">${idx + 1}</td>
          <td class="p-3 font-semibold text-slate-800 font-mono">${item.date}</td>
          <td class="p-3"><span class="px-2 py-0.5 rounded font-bold ${item.badge}">${item.catName}</span></td>
          <td class="p-3 text-slate-700 font-medium">${pLabel}</td>
          <td class="p-3 font-semibold text-slate-900">${item.subject}</td>
          <td class="p-3 text-slate-600">${item.class_name || '--'}</td>
          <td class="p-3 text-right font-bold text-slate-900 font-mono">NT$ ${(item.rate || 0).toLocaleString()}</td>
        </tr>`;
    }).join('');
  }

  function openCategoryModal(catKey) {
    if (!currentMonthlyData) return;
    const meta = CATEGORY_META[catKey];
    if (!meta) return;

    let items = [];
    let rate = 0;
    if (catKey === 'remedial') {
      items = currentMonthlyData.items.remedial;
      rate = currentMonthlyData.rates.morning_remedial;
    } else if (catKey === 'concurrent') {
      items = currentMonthlyData.items.concurrent;
      rate = currentMonthlyData.rates.concurrent;
    } else if (catKey === 'substitute') {
      items = currentMonthlyData.items.substitute;
      rate = currentMonthlyData.rates.substitute;
    } else if (catKey === 'eighth') {
      items = currentMonthlyData.items.eighth_period;
      rate = currentMonthlyData.rates.eighth_period;
    } else if (catKey === 'adjusted') {
      items = currentMonthlyData.items.adjusted;
      rate = 0;
    }

    const subtotal = items.length * rate;

    document.getElementById('categoryModalTitle').textContent = `${currentMonthlyData.year}年${currentMonthlyData.month}月 【${meta.name}】 明細清單`;
    document.getElementById('modalCatCount').textContent = `${items.length} 堂 / 筆`;
    document.getElementById('modalCatRate').textContent = rate > 0 ? `$${rate}/堂` : '無津貼 (調課)';
    document.getElementById('modalCatTotal').textContent = `NT$ ${subtotal.toLocaleString()} 元`;

    const tbody = document.getElementById('categoryModalTbody');
    if (tbody) {
      if (items.length === 0) {
        tbody.innerHTML = `<tr><td colspan="5" class="p-6 text-center text-slate-400">本月無任何【${meta.name}】紀錄</td></tr>`;
      } else {
        tbody.innerHTML = items.map((item, idx) => {
          const pLabel = PERIOD_LABELS[item.period]?.name || `第${item.period}節`;
          return `
            <tr class="hover:bg-slate-50 transition border-b border-slate-100 text-xs">
              <td class="p-2.5 text-slate-400 font-mono text-center">${idx + 1}</td>
              <td class="p-2.5 font-semibold text-slate-800 font-mono">${item.date}</td>
              <td class="p-2.5 text-slate-700">${pLabel}</td>
              <td class="p-2.5 font-semibold text-slate-900">${item.subject} (${item.class_name || ''})</td>
              <td class="p-2.5 text-right font-bold text-slate-900 font-mono">NT$ ${rate.toLocaleString()}</td>
            </tr>`;
        }).join('');
      }
    }

    const modal = document.getElementById('categoryModal');
    if (modal) modal.classList.remove('hidden');
  }

  function closeCategoryModal() {
    const modal = document.getElementById('categoryModal');
    if (modal) modal.classList.add('hidden');
  }

  function exportCSV() {
    if (!currentMonthlyData) return;
    let csv = '\\uFEFF項次,日期,津貼類別,節次,科目名稱,班級,單堂金額(NT$)\\n';
    let idx = 1;

    const exportList = [
      ...currentMonthlyData.items.remedial.map(i => ({...i, cat: '早自修學習扶助', rate: currentMonthlyData.rates.morning_remedial})),
      ...currentMonthlyData.items.concurrent.map(i => ({...i, cat: '超時兼課', rate: currentMonthlyData.rates.concurrent})),
      ...currentMonthlyData.items.substitute.map(i => ({...i, cat: '臨時代課', rate: currentMonthlyData.rates.substitute})),
      ...currentMonthlyData.items.eighth_period.map(i => ({...i, cat: '第八節課後輔導', rate: currentMonthlyData.rates.eighth_period})),
      ...currentMonthlyData.items.adjusted.map(i => ({...i, cat: '課務調動', rate: 0}))
    ];

    exportList.sort((a,b) => (a.date === b.date ? a.period - b.period : a.date.localeCompare(b.date)));

    exportList.forEach(item => {
      const pLabel = PERIOD_LABELS[item.period]?.name || `第${item.period}節`;
      csv += `${idx++},"${item.date}","${item.cat}","${pLabel}","${item.subject}","${item.class_name || ''}",${item.rate}\\n`;
    });

    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `施智凱老師_${currentMonthlyData.year}年${currentMonthlyData.month}月_津貼明細.csv`;
    link.click();
  }

  function submitManualEntry(event) {
    event.preventDefault();
    const date = document.getElementById('manualDate').value;
    const period = parseInt(document.getElementById('manualPeriod').value);
    const course_type = document.getElementById('manualType').value;
    const subject = document.getElementById('manualSubject').value;
    const class_name = document.getElementById('manualClass').value;
    const note = document.getElementById('manualNote').value;

    const newItem = {
      id: Date.now(),
      date,
      period,
      course_type,
      subject,
      class_name,
      classroom: '',
      is_substitute: (course_type === 'substitute' ? 1 : 0),
      is_concurrent: (course_type === 'concurrent' ? 1 : 0),
      note
    };

    const items = getLocalManualItems();
    items.push(newItem);
    saveLocalManualItems(items);

    alert('✅ 補登/記帳成功！');
    event.target.reset();
    switchTab('calculator');
  }

  function loadSettingsUI() {
    const st = getLocalSettings();
    document.getElementById('inputRemedialRate').value = st.morning_remedial_rate || 455;
    document.getElementById('inputConcurrentRate').value = st.concurrent_rate || 455;
    document.getElementById('inputSubstituteRate').value = st.substitute_rate || 455;
    document.getElementById('inputEighthRate').value = st.eighth_period_rate || 540;
  }

  function saveSettings(event) {
    event.preventDefault();
    const st = {
      morning_remedial_rate: document.getElementById('inputRemedialRate').value,
      concurrent_rate: document.getElementById('inputConcurrentRate').value,
      substitute_rate: document.getElementById('inputSubstituteRate').value,
      eighth_period_rate: document.getElementById('inputEighthRate').value
    };
    saveLocalSettings(st);
    alert('✅ 費率設定已儲存！');
  }

  function openMobileModal() {
    const modal = document.getElementById('mobileModal');
    if (modal) {
      const liveUrl = window.location.href;
      document.getElementById('mobileUrlText').value = liveUrl;
      const qrImg = document.getElementById('mobileQrImage');
      if (qrImg) {
        qrImg.src = `https://api.qrserver.com/v1/create-qr-code/?size=200x200&data=${encodeURIComponent(liveUrl)}`;
      }
      modal.classList.remove('hidden');
    }
  }

  function closeMobileModal() {
    const modal = document.getElementById('mobileModal');
    if (modal) modal.classList.add('hidden');
  }

  function copyMobileUrl() {
    const input = document.getElementById('mobileUrlText');
    if (input) {
      input.select();
      navigator.clipboard.writeText(input.value);
      alert('已複製網址！可直接貼在 LINE 或手機瀏覽器開啟');
    }
  }

  function triggerSync() {
    alert('此版本為獨立免伺服器版，已包含 115 學年度全學期 543 堂完整排課資料！');
  }

  // Initial Boot
  window.onload = function() {
    const navSync = document.getElementById('navLastSync');
    if (navSync) navSync.textContent = '最後同步：2026-09-21 (543 堂)';
    loadSchedule('2026-09-21');
  };
</script>
</body>
</html>
"""

full_output = html_head_and_body + standalone_js

# Write to static and to desktop upload folder
target_folder = r"C:\Users\user\Desktop\schedule-app-upload"
os.makedirs(target_folder, exist_ok=True)
target_file = os.path.join(target_folder, "index.html")

with open(target_file, "w", encoding="utf-8") as f:
    f.write(full_output)

print(f"Successfully generated standalone index.html at {target_file} ({len(full_output)} bytes)")
