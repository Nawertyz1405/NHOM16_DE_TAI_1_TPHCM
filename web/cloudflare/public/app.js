// Static client for the precomputed forecasts (data produced by cloudflare/scripts/precompute.py
// with the original Flask/notebook code – no model is re-implemented here).
const $ = (s, r = document) => r.querySelector(s);
const fmt = (v, d = 2) => (v == null || !Number.isFinite(v) ? '–' : v.toLocaleString('vi-VN', { minimumFractionDigits: d, maximumFractionDigits: d }));
const vnDate = (iso) => iso.split('-').reverse().join('/');
const addDays = (iso, n) => { const x = new Date(iso + 'T00:00:00Z'); x.setUTCDate(x.getUTCDate() + n); return x.toISOString().slice(0, 10); };
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

const getJson = async (url) => { const r = await fetch(url); if (!r.ok) throw new Error(String(r.status)); return r.json(); };
const [meta, history, forecasts] = await Promise.all([getJson('/data/meta.json'), getJson('/data/history.json'), getJson('/data/forecasts.json')]);
const levelOf = Object.fromEntries(meta.levels.map((l) => [l.name, l]));
const valid = new Set(meta.valid_days);

const day = $('#day');
// The user picks the day to forecast (t+1); the model input is the measured day before it (t).
const FIRST = addDays(meta.min_date, 1), LAST = addDays(meta.max_date, 1);
day.min = FIRST; day.max = LAST;
$('#range').textContent = `Chọn ngày từ ${vnDate(FIRST)} đến ${vnDate(LAST)}; kết quả hiện ngay khi chọn. Một số ngày thiếu số đo nên không dự báo được.`;
$('#scale').innerHTML = meta.levels.map((l) => `<li style="background:${l.bg};color:${l.fg}">${esc(l.name)}<br>${esc(l.range)}</li>`).join('');
const showNext = () => { $('#next').textContent = day.value ? `Dự báo dựa trên số đo ngày ${vnDate(addDays(day.value, -1))}` : ''; };

function status(msg, isError) {
  const s = $('#status'); s.hidden = !msg; s.className = 'card status' + (isError ? ' err' : ''); s.innerHTML = msg || '';
}
const setF = (name, v) => document.querySelectorAll(`[data-f="${name}"]`).forEach((n) => { n.textContent = v; });

function paint(el, levelName) {
  const l = levelOf[levelName]; el.style.background = l.bg; el.style.color = l.fg; return l;
}

function chart(stationId, origin, target, fcValue) {
  const from = addDays(origin, -29);
  const obs = (history[stationId] || []).filter(([d]) => d >= from && d <= target);
  // A forecast made from origin d is for d+1: plot it at d+1.
  const fc = (forecasts[stationId] || []).map(([d, v]) => [addDays(d, 1), v]).filter(([d]) => d >= from && d <= target);
  const W = 860, H = 260, L = 44, R = 14, T = 14, B = 30;
  const t0 = Date.parse(from), t1 = Date.parse(target);
  const vals = [...obs.map((o) => o[1]), ...fc.map((f) => f[1]), fcValue];
  const ymax = Math.max(50, Math.ceil(Math.max(...vals) / 25) * 25);
  const x = (d) => L + ((Date.parse(d) - t0) / Math.max(1, t1 - t0)) * (W - L - R);
  const y = (v) => H - B - (v / ymax) * (H - T - B);
  // VN_AQI background bands for PM2.5 (24 h): 0–25 Tốt, 25–50 Trung bình, 50–80 Kém, 80–150 Xấu, 150–250 Rất xấu.
  const bands = [[0, 25, 'Tốt'], [25, 50, 'Trung bình'], [50, 80, 'Kém'], [80, 150, 'Xấu'], [150, 250, 'Rất xấu'], [250, 500, 'Nguy hại']]
    .filter(([a]) => a < ymax).map(([a, b, n]) => `<rect x="${L}" width="${W - L - R}" y="${y(Math.min(b, ymax))}" height="${y(a) - y(Math.min(b, ymax))}" fill="${levelOf[n].bg}" opacity=".16"/>`).join('');
  const path = (pts, cls) => {
    let d = '', prev = null;
    for (const [dd, v] of pts) { const gap = prev && Date.parse(dd) - Date.parse(prev) > 86400e3; d += `${!prev || gap ? 'M' : 'L'}${x(dd).toFixed(1)},${y(v).toFixed(1)}`; prev = dd; }
    return `<path d="${d}" class="${cls}"/>`;
  };
  const ticks = [0, ymax / 2, ymax].map((v) => `<text x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text><line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="#d9e0e3"/>`).join('');
  const xt = [from, addDays(from, 10), addDays(from, 20), target].map((d) => `<text x="${x(d)}" y="${H - 8}" text-anchor="middle">${vnDate(d).slice(0, 5)}</text>`).join('');
  $('#chart').innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Biểu đồ PM2.5 thực đo và dự báo 30 ngày">
    <style>text{font:12px system-ui,sans-serif;fill:#53636b}.o{fill:none;stroke:#17242b;stroke-width:2.2}.f{fill:none;stroke:#1f5f74;stroke-width:2;stroke-dasharray:6 4}</style>
    ${bands}${ticks}${xt}${path(fc, 'f')}${path(obs, 'o')}
    ${obs.map(([d, v]) => `<circle cx="${x(d)}" cy="${y(v)}" r="2.6" fill="#17242b"><title>${vnDate(d)}: thực đo ${fmt(v)} µg/m³</title></circle>`).join('')}
    <circle cx="${x(target)}" cy="${y(fcValue)}" r="7" fill="#fff" stroke="#1f5f74" stroke-width="3"><title>${vnDate(target)}: dự báo ${fmt(fcValue)} µg/m³</title></circle>
  </svg>`;
}

function weather(list) {
  const rows = [['temp', 'Nhiệt độ trung bình', '°C'], ['tmin', 'Nhiệt độ thấp nhất', '°C'], ['tmax', 'Nhiệt độ cao nhất', '°C'], ['rh', 'Độ ẩm', '%'], ['rain', 'Tổng lượng mưa', 'mm'], ['pressure', 'Áp suất bề mặt', 'hPa'], ['speed', 'Tốc độ gió', 'km/h'], ['direction', 'Hướng gió (từ)', '°']];
  $('#weather').innerHTML = list.map((it, i) => `<details class="weather-day" ${i === 0 ? 'open' : ''}><summary>${esc(it.label)} · ${esc(it.date)}</summary>${
    it.data ? `<p class="hint">${it.data.hours}/24 giờ có bản ghi${it.data.valid < 24 ? '; thiếu giờ, tổng mưa chỉ tính các giờ có dữ liệu' : ''}.</p><div class="metrics">${rows.map(([k, label, u]) => `<div class="metric">${label}<b>${it.data[k] == null ? 'Không có' : `${fmt(it.data[k], 1)} ${u}`}</b></div>`).join('')}</div>`
      : '<p>Chưa có dữ liệu khí tượng cho ngày này trong bộ dữ liệu.</p>'}</details>`).join('');
}

async function show(targetIso, push) {
  if (!targetIso) return;
  const iso = addDays(targetIso, -1); // ngày t có số đo
  if (targetIso > LAST) { $('#result').hidden = true; return status(`Dữ liệu hiện có đến ${vnDate(meta.max_date)} nên dự báo xa nhất được cho ngày ${vnDate(LAST)}. Ngày ${vnDate(targetIso)} chưa dự báo được.`, true); }
  if (targetIso < FIRST) { $('#result').hidden = true; return status(`Dữ liệu bắt đầu từ ${vnDate(meta.min_date)} – hãy chọn ngày từ ${vnDate(FIRST)} trở đi.`, true); }
  if (!valid.has(iso)) { $('#result').hidden = true; return status(`Ngày ${vnDate(iso)} (ngày trước ngày được chọn) không có số đo PM2.5 hợp lệ nên không dự báo được ngày ${vnDate(targetIso)}.`, true); }
  status('Đang tải kết quả…');
  let j;
  try { j = await getJson(`/data/days/${iso}.json`); } catch { $('#result').hidden = true; return status('Không tải được kết quả. Vui lòng thử lại.', true); }
  if (push) history_push(targetIso);
  if (j.error) { $('#result').hidden = true; return status(`<strong>Không thể dự báo.</strong> ${esc(j.error)}`, true); }
  status('');
  const r = j.result, target = addDays(iso, 1);
  setF('target', r.day); setF('target2', r.day); setF('origin', r.origin); setF('station', j.station);
  setF('value', fmt(r.value)); setF('aqi', r.aqi); setF('level', r.level); setF('level3', r.level);
  setF('model', r.model); setF('rmse', fmt(r.rmse)); setF('samples', r.samples); setF('filled', r.filled);
  const lv = paint($('#fc-block'), r.level);
  setF('risk', lv.risk); setF('advice', lv.advice); $('#advice').style.setProperty('--lvl', lv.bg);
  const a = j.actual;
  $('#actual-box').innerHTML = a
    ? `<div class="aqi-block" id="ac-block"><div class="num">${fmt(a.value)}<small>µg/m³</small></div><div class="lvl">${esc(a.level)} · AQI ${a.aqi}</div></div>
       <div class="metrics"><div class="metric">Sai số tuyệt đối<b>${fmt(a.error)} µg/m³</b></div><div class="metric">Sai số tương đối<b>${a.pct == null ? 'Không xác định' : fmt(a.pct) + '%'}</b></div>
       <div class="metric">Chênh lệch AQI<b>${Math.abs(r.aqi - a.aqi)} điểm</b></div><div class="metric">So sánh mức<b>${r.level === a.level ? 'Cùng mức' : 'Khác mức'}</b></div></div>
       <p class="hint">${a.hours}/24 giờ có số đo${a.hours < 24 ? ' – ngày thiếu giờ, trung bình có thể chưa đại diện cả ngày' : ''}. Dự báo ${a.signed > 0 ? 'cao hơn' : a.signed < 0 ? 'thấp hơn' : 'bằng'} thực đo${a.signed ? ' ' + fmt(a.error) + ' µg/m³' : ''}.</p>`
    : '<div class="aqi-block none">Chưa có số đo hợp lệ – chưa thể tính sai số.</div>';
  if (a) paint($('#ac-block'), a.level);
  chart(String(j.station_id), iso, target, r.value);
  weather(j.weather || []);
  $('#result').hidden = false;
}
function history_push(target) { const u = new URL(location.href); u.searchParams.delete('t'); u.searchParams.set('ngay', target); window.history.replaceState({ ngay: target }, '', u); }
const fromUrl = () => { const q = new URL(location.href).searchParams; return q.get('ngay') || (q.get('t') ? addDays(q.get('t'), 1) : null); };

$('#pick').addEventListener('submit', (e) => e.preventDefault());
// Hiện kết quả ngay khi chọn ngày (không cần bấm nút).
day.addEventListener('change', () => { showNext(); show(day.value, true); });
window.addEventListener('popstate', () => { const d = fromUrl() || LAST; day.value = d; showNext(); show(d, false); });
// Mặc định: ngày dự báo mới nhất có thể (ngày sau ngày có số đo cuối cùng).
const lastValid = meta.valid_days[meta.valid_days.length - 1];
const first = fromUrl() || addDays(lastValid, 1);
day.value = first; showNext(); show(first, false);
