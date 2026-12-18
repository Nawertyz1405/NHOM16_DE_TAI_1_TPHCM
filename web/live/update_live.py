#!/usr/bin/env python3
"""Cập nhật dữ liệu mới mỗi ngày cho website dự báo PM2.5 (trạm CMT8).

Không viết lại thuật toán: các hàm thu thập (OpenAQClient, OpenMeteoClient), tiền xử lý (D2) và
xây dựng đặc trưng (D3) được lấy NGUYÊN VĂN từ notebooks/Phan_D.ipynb rồi chạy trên chuỗi giờ đo
đã lưu + phần giờ đo mới. Mô hình và dự báo vẫn do web/app.py + web/core.py thực hiện như cũ.

Đầu ra (web/live/):
  pm25_hourly.csv, era5_hourly.csv  – giờ đo mới tích lũy sau bản chụp nghiên cứu
  features_live.csv                 – các ngày mới của CMT8, cùng 71 cột với features.csv
  weather_daily_live.csv            – khí tượng ngày để hiển thị (cùng cột với weather_daily.csv)
  status.json                       – thời điểm cập nhật, ngày cuối, kiểm tra khớp với bản chụp

    OPENAQ_API_KEY=... python web/live/update_live.py            # tải mới rồi dựng bảng
    python web/live/update_live.py --offline                     # chỉ dựng lại từ dữ liệu đã có
"""
from __future__ import annotations

import argparse, ast, base64, gzip, io, json, os, sys, warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings('ignore')
WEB = Path(__file__).resolve().parents[1]
ROOT = WEB.parent
LIVE = WEB / 'live'
NOTEBOOK = ROOT / 'notebooks' / 'Phan_D.ipynb'
SID, SENSOR = 3276359, 11357424            # CMT8 (AirGradient), cảm biến PM2.5 trong DANH_SACH_2_TRAM_SU_DUNG.csv
LAT, LON = 10.78533, 106.67029
REFETCH_DAYS = 45                           # như D4.8: mỗi lần tải lại 45 ngày gần nhất để nhận số đo đến muộn
CELLS = (16, 29, 39, 50)                    # D1 clients, D2 tiền xử lý + VN_AQI, D2.6, D3 đặc trưng


def notebook_namespace():
    """Chạy các định nghĩa hàm/lớp/hằng số của các ô notebook, bỏ phần gọi API và hiển thị."""
    nb = json.loads(NOTEBOOK.read_text(encoding='utf-8'))
    ns = {'__name__': 'phan_d', 'STATUS_SUMMARY': {}, 'display': lambda *a, **k: None,
          'df_fire_daily': None, 'FIRE_FEATURE_NAMES': []}
    for i in CELLS:
        src = ''.join(nb['cells'][i]['source'])
        tree = ast.parse(src)
        keep = []
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.ClassDef)):
                keep.append(node)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                if all(isinstance(t, ast.Name) and t.id.isupper() for t in targets):
                    keep.append(node)
        for node in keep:
            code = compile(ast.Module(body=[node], type_ignores=[]), f'Phan_D.ipynb[cell {i}]', 'exec')
            try:
                exec(code, ns)
            except Exception as exc:  # hằng số phụ thuộc biến của ô khác: không cần cho bước này
                if isinstance(node, (ast.Import, ast.ImportFrom)) and isinstance(exc, ModuleNotFoundError) \
                        and exc.name.split('.')[0] in ('IPython', 'google', 'matplotlib', 'dotenv'):
                    continue                          # chỉ dùng để hiển thị trong Colab
                if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom)):
                    raise
                print(f'  bỏ qua hằng số ở ô {i}: {exc}')
    return ns


def read_snapshot(name):
    p = WEB / name
    return pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode((p.with_suffix('.csv.gz.b64')).read_bytes()))))


def merge_hours(old, new, keys):
    x = pd.concat([old, new], ignore_index=True)
    x['datetime_utc'] = pd.to_datetime(x['datetime_utc'], utc=True, format='mixed')
    return x.drop_duplicates(keys, keep='last').sort_values('datetime_utc').reset_index(drop=True)


def load_hours():
    snap = ROOT / 'data' / 'snapshots' / 'D4_08'
    pm = pd.read_csv(snap / 'PM25_HOURLY.csv'); pm = pm[pm.station_id.eq(SID)]
    wx = pd.read_csv(snap / 'ERA5_HOURLY.csv'); wx = wx[wx.station_id.eq(SID)]
    if (LIVE / 'pm25_hourly.csv').exists(): pm = merge_hours(pm, pd.read_csv(LIVE / 'pm25_hourly.csv'), ['station_id', 'sensor_id', 'datetime_utc'])
    else: pm = merge_hours(pm, pm.iloc[:0], ['station_id', 'sensor_id', 'datetime_utc'])
    if (LIVE / 'era5_hourly.csv').exists(): wx = merge_hours(wx, pd.read_csv(LIVE / 'era5_hourly.csv'), ['station_id', 'datetime_utc'])
    else: wx = merge_hours(wx, wx.iloc[:0], ['station_id', 'datetime_utc'])
    return pm, wx


def fetch(ns, pm, wx, log):
    now = pd.Timestamp.now(tz='UTC').floor('h')
    start = min(now - pd.Timedelta(days=REFETCH_DAYS), pm.datetime_utc.max() - pd.Timedelta(days=2))
    aq = ns['OpenAQClient'](api_key=os.environ['OPENAQ_API_KEY'], cache_dir=str(LIVE / '.cache' / 'openaq'),
                            min_request_interval_s=1.25, timeout=65, max_retries=6)
    new, prov = aq.fetch_sensor_hours(SENSOR, SID, start.isoformat(), now.isoformat(), chunk_days=7, use_cache=False)
    log.append({'kind': 'PM2.5 OpenAQ', 'from': start.isoformat(), 'records': int(len(new)),
                'incomplete_chunks': prov.get('incomplete_chunks') if isinstance(prov, dict) else None})
    if len(new): pm = merge_hours(pm, new, ['station_id', 'sensor_id', 'datetime_utc'])
    om = ns['OpenMeteoClient'](cache_dir=str(LIVE / '.cache' / 'openmeteo'), timeout=90, max_retries=5)
    ws = (wx.datetime_utc.max() - pd.Timedelta(days=2)).date()
    neww, provw = om.fetch_hourly_weather(LAT, LON, str(ws), str(now.date()), SID, use_cache=False)
    log.append({'kind': 'ERA5 Open-Meteo', 'from': str(ws), 'records': int(len(neww)),
                'status': provw.get('status') if isinstance(provw, dict) else None})
    if len(neww): wx = merge_hours(wx, neww, ['station_id', 'datetime_utc'])
    return pm, wx


def weather_daily(wx):
    """Khí tượng ngày để HIỂN THỊ (không phải đặc trưng mô hình) theo ngày giờ Việt Nam."""
    m = wx.copy()
    m['date'] = m.datetime_utc.dt.tz_convert('Asia/Ho_Chi_Minh').dt.strftime('%Y-%m-%d')
    rad = np.deg2rad(m.wind_direction_10m.astype(float)); spd = m.wind_speed_10m.astype(float)
    m['u'] = -spd * np.sin(rad); m['v'] = -spd * np.cos(rad)
    g = m.groupby(['station_id', 'date'])
    d = g.agg(hours=('datetime_utc', 'size'), temp=('temperature_2m', 'mean'), tmin=('temperature_2m', 'min'),
              tmax=('temperature_2m', 'max'), rh=('relative_humidity_2m', 'mean'),
              rain=('precipitation', lambda s: s.sum(min_count=1)), pressure=('surface_pressure', 'mean'),
              speed=('wind_speed_10m', 'mean'), u=('u', 'mean'), v=('v', 'mean'),
              valid=('temperature_2m', 'count')).reset_index()
    d['direction'] = (np.degrees(np.arctan2(-d.u, -d.v)) + 360) % 360
    return d[['station_id', 'date', 'hours', 'temp', 'tmin', 'tmax', 'rh', 'rain', 'pressure', 'speed', 'u', 'v', 'direction', 'valid']]


def build(ns, pm, wx):
    """D2 + D3 nguyên văn của notebook trên toàn bộ chuỗi CMT8 (để lag/rolling/nhãn đúng như bản nghiên cứu)."""
    clean, _ = ns['preprocess_hourly_pm25'](pm.copy())
    daily = ns['apply_vn_aqi_to_daily'](ns['aggregate_daily_pm25'](clean))
    if 'vn_aqi_tong_hop' in ns:
        r = [ns['vn_aqi_tong_hop']({'PM2.5': v}) for v in daily['pm25_target_observed']]
        daily['vn_aqi_tong_hop'] = [x for x, _, _ in r]; daily['vn_aqi_thong_so_quyet_dinh'] = [y for _, y, _ in r]
        daily['vn_aqi_thong_so_tham_gia'] = [', '.join(z) if isinstance(z, (list, tuple)) else z for _, _, z in r]
    feat, _cols = ns['build_feature_table'](daily, wx.assign(datetime_utc=wx.datetime_utc.astype(str)))
    feat = feat[feat.station_id.eq(SID)].copy()
    feat['station_3276359'] = 1.0
    return feat


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--offline', action='store_true'); a = ap.parse_args()
    LIVE.mkdir(exist_ok=True)
    ns = notebook_namespace()
    pm, wx = load_hours(); log = []
    pm_snap, wx_snap = pm.copy(), wx.copy()
    if not a.offline:
        if not os.environ.get('OPENAQ_API_KEY', '').strip():
            sys.exit('Thiếu OPENAQ_API_KEY (đặt trong GitHub Secrets / biến môi trường; không ghi vào Git).')
        pm, wx = fetch(ns, pm, wx, log)

    feat = build(ns, pm, wx)

    snap = read_snapshot('features.csv')
    labels = {c.split(' – ')[0]: c for c in snap.columns}
    snap.columns = [c.split(' – ')[0] for c in snap.columns]
    snap['date'] = pd.to_datetime(snap['date'])
    snap_max = snap.loc[snap.station_id.eq(SID), 'date'].max()

    # Kiểm tra mã: chỉ dùng giờ đo của bản chụp, dựng lại 30 ngày cuối phải khớp features.csv đã công bố
    # (số đo OpenAQ tải lại có thể được nhà cung cấp sửa, nên không so phần dữ liệu mới tải).
    ref = build(ns, pm_snap, wx_snap)
    check_cols = ['pm25_target_observed', 'pm25_lag0', 'pm25_lag1', 'pm25_lag7', 'pm25_lag14', 'pm25_roll_mean_7',
                  'pm25_roll_mean_14', 'temp_mean', 'rh_mean', 'wind_u_mean', 'is_tet', 'fourier_sin1']
    win = snap[snap.station_id.eq(SID) & snap.date.gt(snap_max - pd.Timedelta(days=30))].set_index('date')
    mine = ref.set_index('date').reindex(win.index)
    diffs = {c: float(np.nanmax(np.abs(mine[c].astype(float) - win[c].astype(float)))) if c in mine else None for c in check_cols}
    nan_mismatch = {c: int((mine[c].isna() != win[c].isna()).sum()) for c in check_cols if c in mine}
    parity_ok = all(v is not None and (np.isnan(v) or v < 1e-6) for v in diffs.values()) and not any(nan_mismatch.values())

    # Như D4.8: chỉ dùng ngày đã kết thúc (giờ Việt Nam); ngày hôm nay còn đang đo nên chưa đưa vào.
    closed = pd.Timestamp.now(tz='Asia/Ho_Chi_Minh').normalize().tz_localize(None) - pd.Timedelta(days=1)
    new = feat[feat.date.gt(snap_max) & feat.date.le(closed)].copy()
    # Ngày cuối của bản chụp chưa có nhãn t+1 lúc chụp; nay đã có số đo ngày sau nên điền nhãn (chỉ hàng này).
    last = feat[feat.date.eq(snap_max)]
    fix = {}
    if len(last) and pd.notna(last.iloc[0].get('target_pm25_t1')):
        fix = {'date': snap_max.strftime('%Y-%m-%d'), 'target_pm25_t1': float(last.iloc[0]['target_pm25_t1']),
               'next_date': str(pd.Timestamp(last.iloc[0]['next_date']).date())}
    for c in snap.columns:
        if c not in new: new[c] = np.nan            # 9 biến cháy FIRMS: chưa có số liệu thời gian thực -> NaN, app dùng trung vị quá khứ
    new = new[list(snap.columns)]
    new['date'] = pd.to_datetime(new['date']).dt.strftime('%Y-%m-%d')
    for c in ('next_date', 'target_date'):
        new[c] = pd.to_datetime(new[c]).dt.strftime('%Y-%m-%d')
    new.rename(columns=labels).to_csv(LIVE / 'features_live.csv', index=False)

    wd = weather_daily(wx)
    wd[wd.date.gt(snap_max.strftime('%Y-%m-%d')) | wd.date.ge((snap_max - pd.Timedelta(days=10)).strftime('%Y-%m-%d'))].to_csv(LIVE / 'weather_daily_live.csv', index=False)

    cut = snap_max - pd.Timedelta(days=60)
    pm[pm.datetime_utc.ge(cut.tz_localize('UTC'))].to_csv(LIVE / 'pm25_hourly.csv', index=False)
    wx[wx.datetime_utc.ge(cut.tz_localize('UTC'))].to_csv(LIVE / 'era5_hourly.csv', index=False)

    valid_new = new[new.quality_status.eq('VALID') & new.pm25_target_observed.notna()]
    status = {'updated_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'station_id': SID,
              'snapshot_last_day': snap_max.strftime('%Y-%m-%d'),
              'live_days': int(len(new)), 'live_valid_days': int(len(valid_new)),
              'last_valid_day': valid_new.date.max() if len(valid_new) else snap_max.strftime('%Y-%m-%d'),
              'last_hour_utc': pm.datetime_utc.max().isoformat(), 'last_weather_hour_utc': wx.datetime_utc.max().isoformat(),
              'snapshot_label_fix': fix,
              'parity_last30_vs_snapshot': {'ok': bool(parity_ok), 'max_abs_diff': diffs, 'nan_mismatch': nan_mismatch},
              'fetch': log}
    (LIVE / 'status.json').write_text(json.dumps(status, ensure_ascii=False, indent=1, default=str), encoding='utf-8')
    print(json.dumps({k: status[k] for k in ('snapshot_last_day', 'live_days', 'live_valid_days', 'last_valid_day')}, ensure_ascii=False))
    print('Khớp bản chụp 30 ngày cuối:', 'PASS' if parity_ok else 'FAIL', diffs, nan_mismatch)
    if not parity_ok:
        sys.exit('Dựng lại đặc trưng KHÔNG khớp bản chụp nghiên cứu – dừng, không cập nhật website.')


if __name__ == '__main__':
    main()
