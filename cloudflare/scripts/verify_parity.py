"""Đối chiếu bản Cloudflare (JSON tính sẵn) với (1) web Flask gốc và (2) notebook Phần D.

(1) Với từng ngày mẫu: gọi web Flask gốc qua test client (POST rồi GET như người dùng), lấy giá trị
    PM2.5 dự báo, AQI, mức và sai số thực đo trên trang HTML; so với JSON mà site Cloudflare đọc.
(2) Notebook D4 (results/part_D/D4/D4_DU_BAO_PM25_NGAY_KE_TIEP_THEO_TRAM.csv của NHOM16_DE_TAI_1_TPHCM):
    trạm 7440, ngày t = 2023-07-16 → Elastic Net 14.82104491116353 µg/m³, 1 927 mẫu huấn luyện.

    python cloudflare/scripts/verify_parity.py --data cloudflare/public/data --sample 24 --report parity.json
"""
import argparse, json, os, random, re, sys, time, warnings
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
os.environ.pop('PM25_DEMO_PASSWORD', None); warnings.filterwarnings('ignore')
import app as web  # noqa: E402

NOTEBOOK = {'day': '2023-07-16', 'station': 7440, 'model': 'Elastic Net', 'value': 14.82104491116353, 'samples': 1927}

def flask_page(client, day):
    client.post('/', data={'day': day})
    for _ in range(600):
        html = client.get(f'/?forecast={day}').get_data(as_text=True)
        if 'Đang tính dự báo' not in html: return html
        time.sleep(0.5)
    raise TimeoutError(day)

def num(s): return float(s.replace(',', '.'))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data', required=True); ap.add_argument('--sample', type=int, default=24)
    ap.add_argument('--report', default='parity.json'); a = ap.parse_args()
    data = Path(a.data); client = web.app.test_client(); rows = []
    days = sorted(p.stem for p in (data / 'days').glob('*.json'))
    random.seed(16); pick = sorted(set(random.sample(days, min(a.sample, len(days))) + [web.DEMO_DAY, NOTEBOOK['day']]) & set(days))
    for d in pick:
        j = json.loads((data / 'days' / f'{d}.json').read_text(encoding='utf-8')); html = flask_page(client, d)
        row = {'day': d}
        if 'error' in j:
            row.update(expected_error=j['error'], ok=j['error'] in html)
        else:
            r = j['result']; m = re.search(r'<div class="value">([\d.,]+) <span class="unit">', html)
            lvl = re.search(r'<div class="level">AQI (\d+) · ([^<]+)</div>', html)
            row.update(json_value=r['value'], flask_value=num(m.group(1)) if m else None,
                       json_aqi=r['aqi'], flask_aqi=int(lvl.group(1)) if lvl else None,
                       json_level=r['level'], flask_level=lvl.group(2).strip() if lvl else None)
            row['ok'] = row['flask_value'] is not None and abs(row['json_value'] - row['flask_value']) < 0.005 \
                and row['json_aqi'] == row['flask_aqi'] and row['json_level'] == row['flask_level']
        rows.append(row); print(('PASS' if row['ok'] else 'FAIL'), d, flush=True)
    nb = json.loads((data / 'days' / f"{NOTEBOOK['day']}.json").read_text(encoding='utf-8'))
    nb_ok = nb['station_id'] == NOTEBOOK['station'] and nb['result']['model'] == NOTEBOOK['model'] \
        and abs(nb['result']['value'] - round(NOTEBOOK['value'], 2)) < 0.005 and nb['result']['samples'] == NOTEBOOK['samples']
    report = {'web_vs_cloudflare': {'checked': len(rows), 'passed': sum(r['ok'] for r in rows), 'rows': rows},
              'notebook_D4': {**NOTEBOOK, 'cloudflare': nb['result'], 'ok': nb_ok}}
    Path(a.report).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    print('notebook D4', 'PASS' if nb_ok else 'FAIL'); sys.exit(0 if nb_ok and all(r['ok'] for r in rows) else 1)

if __name__ == '__main__':
    main()
