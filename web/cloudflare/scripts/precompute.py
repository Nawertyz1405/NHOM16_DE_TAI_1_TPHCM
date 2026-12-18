"""Tính sẵn kết quả dự báo cho mọi ngày t hợp lệ bằng CHÍNH mã web gốc (app.py / core.py).

Dữ liệu web là bản chụp cố định (features.csv, weather_daily.csv), nên kết quả của từng ngày là
xác định: chạy một lần, lưu JSON, rồi bản Cloudflare chỉ đọc JSON (không cài lại thuật toán bằng
ngôn ngữ khác, tránh sai lệch số học). Kiểm chứng: cloudflare/scripts/verify_parity.py.

    python cloudflare/scripts/precompute.py --out cloudflare/public/data --shard 0 --shards 20
"""
import argparse, json, os, sys, time, warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.pop('PM25_DEMO_PASSWORD', None)
warnings.filterwarnings('ignore', category=RuntimeWarning)
import numpy as np  # noqa: E402
import app as web   # noqa: E402

def clean(v):
    if isinstance(v, dict): return {k: clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)): return [clean(x) for x in v]
    if isinstance(v, (np.integer,)): return int(v)
    if isinstance(v, (np.floating, float)):
        f = float(v); return f if np.isfinite(f) else None
    return v

def valid_days():
    return sorted(web.df.loc[web.VALID_OBSERVATIONS, 'date'].dt.strftime('%Y-%m-%d').unique())

def one(day):
    sid = web.select_station(day)
    out = {'day': day, 'station_id': sid, 'station': web.STATIONS.get(sid, str(sid))}
    try:
        r = web.predict(sid, day)
        out.update(result=r, actual=web.compare(sid, day, r), weather=web.weather_for(sid, day))
    except ValueError as exc:  # same message the Flask page shows (status 422)
        out['error'] = str(exc)
    return clean(out)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True); ap.add_argument('--shard', type=int, default=0)
    ap.add_argument('--shards', type=int, default=1); ap.add_argument('--days', nargs='*')
    a = ap.parse_args()
    out = Path(a.out); (out / 'days').mkdir(parents=True, exist_ok=True)
    days = a.days or valid_days()[a.shard::a.shards]
    t0 = time.time()
    for i, d in enumerate(days, 1):
        p = out / 'days' / f'{d}.json'
        if p.exists(): continue
        p.write_text(json.dumps(one(d), ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        if i % 10 == 0: print(f'{i}/{len(days)} {time.time()-t0:.0f}s', flush=True)
    meta = {'min_date': web.MIN_DATE, 'max_date': web.MAX_DATE, 'demo_day': web.DEMO_DAY,
            'valid_days': valid_days(), 'stations': {str(k): v for k, v in web.STATIONS.items()},
            'levels': [dict(zip(['name', 'range', 'bg', 'fg', 'risk', 'advice'], l)) for l in web.LEVELS]}
    (out / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False), encoding='utf-8')

if __name__ == '__main__':
    main()
