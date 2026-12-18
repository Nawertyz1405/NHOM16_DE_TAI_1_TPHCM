"""Gộp kết quả đã tính (days/*.json) thành chuỗi cho biểu đồ + lịch sử thực đo theo trạm.

    python cloudflare/scripts/build_series.py --out cloudflare/public/data
"""
import argparse, json, os, sys, warnings
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.pop('PM25_DEMO_PASSWORD', None); warnings.filterwarnings('ignore')
import app as web  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); a = ap.parse_args()
out = Path(a.out)
obs = web.df[web.VALID_OBSERVATIONS][['station_id', 'date', 'pm25_target_observed', 'observed_hours']]
history = {str(int(s)): [[d.strftime('%Y-%m-%d'), round(float(v), 2), int(h)] for _, (s2, d, v, h) in g.iterrows()]
           for s, g in obs.sort_values('date').groupby('station_id')}
(out / 'history.json').write_text(json.dumps(history, separators=(',', ':')), encoding='utf-8')
series, missing = {}, []
for day in web.df.loc[web.VALID_OBSERVATIONS, 'date'].dt.strftime('%Y-%m-%d').unique():
    p = out / 'days' / f'{day}.json'
    if not p.exists(): missing.append(day); continue
    j = json.loads(p.read_text(encoding='utf-8'))
    if 'result' in j:
        series.setdefault(str(j['station_id']), []).append([day, j['result']['value'], j['result']['aqi']])
for v in series.values(): v.sort()
(out / 'forecasts.json').write_text(json.dumps(series, separators=(',', ':')), encoding='utf-8')
print(f'history stations={len(history)} forecasts={sum(map(len, series.values()))} missing_days={len(missing)}')
if missing and os.environ.get('ALLOW_MISSING') != '1': sys.exit(f'missing {len(missing)} days, e.g. {missing[:5]}')
