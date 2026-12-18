import base64
import gzip
import json
import os
import secrets
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from pathlib import Path
from functools import lru_cache
from datetime import date
import numpy as np
import pandas as pd
from flask import Flask, Response, redirect, request, render_template_string, url_for
from core import OLSRegressor, RidgeSVD, ElasticNetCD, _fit_standardizer, _apply_standardizer, _d4_prepare_latest_inputs, _d4_reselect_lambdas_by_past_only, date_based_rolling_origin_splits, compute_vn_aqi_pm25, classify_vn_aqi_level
app=Flask(__name__)
DEMO_PASSWORD = os.environ.get('PM25_DEMO_PASSWORD')
REQUIRE_LOGIN = os.environ.get('PM25_REQUIRE_LOGIN', 'false').lower() == 'true'
if REQUIRE_LOGIN and not DEMO_PASSWORD:
    raise RuntimeError('Set PM25_DEMO_PASSWORD when login is enabled.')


@app.before_request
def require_demo_password():
    if not REQUIRE_LOGIN or request.endpoint == 'health':
        return None
    credentials = request.authorization
    if (
        credentials and credentials.type == 'basic'
        and credentials.username == 'demo'
        and secrets.compare_digest((credentials.password or '').encode(), DEMO_PASSWORD.encode())
    ):
        return None
    return Response('Cần đăng nhập để dùng bản thử.', 401, {
        'WWW-Authenticate': 'Basic realm="PM2.5 demo", charset="UTF-8"',
        'Cache-Control': 'no-store',
    })


@app.get('/health')
def health():
    return {'status': 'ok'}


def read_csv_snapshot(name):
    source = Path(__file__).with_name(name)
    if source.is_file():
        return pd.read_csv(source)
    archive = source.with_suffix('.csv.gz.b64')
    return pd.read_csv(BytesIO(gzip.decompress(base64.b64decode(archive.read_bytes()))))


df=read_csv_snapshot('features.csv'); df.columns=[c.split(' – ')[0] for c in df.columns]
df['date'] = pd.to_datetime(df['date'], format='%Y-%m-%d')
# Dữ liệu mới sau bản chụp (live/update_live.py dựng bằng chính hàm D2/D3 của notebook); bản chụp giữ nguyên.
LIVE_DIR = Path(__file__).with_name('live')
if (LIVE_DIR / 'features_live.csv').is_file():
    _live = pd.read_csv(LIVE_DIR / 'features_live.csv'); _live.columns = [c.split(' – ')[0] for c in _live.columns]
    _live['date'] = pd.to_datetime(_live['date'], format='%Y-%m-%d')
    _fix = json.loads((LIVE_DIR / 'status.json').read_text(encoding='utf-8')).get('snapshot_label_fix') if (LIVE_DIR / 'status.json').is_file() else None
    if _fix:  # nhãn t+1 của ngày cuối bản chụp, nay đã có số đo ngày sau
        _m = df['station_id'].eq(_live['station_id'].iloc[0]) & df['date'].eq(pd.Timestamp(_fix['date'])) & df['target_pm25_t1'].isna()
        df.loc[_m, 'target_pm25_t1'] = _fix['target_pm25_t1']; df.loc[_m, 'next_date'] = _fix['next_date']
    df = pd.concat([df, _live[df.columns]], ignore_index=True).drop_duplicates(['station_id', 'date'], keep='first').reset_index(drop=True)
VALID_OBSERVATIONS = df['pm25_target_observed'].notna() & df['quality_status'].eq('VALID')
features=['pm25_lag'+str(k) for k in [0,1,2,3,7,14]]+['pm25_roll_mean_7','pm25_roll_mean_14','day_of_week','is_weekend','month','day_of_year','is_dry_season','is_tet','is_pre_tet','is_post_tet','fourier_sin1','fourier_cos1','fourier_sin2','fourier_cos2','temp_mean','rh_mean','precip_sum','pressure_mean','wind_speed_mean','wind_u_mean','wind_v_mean']+[c for c in df if c.startswith(('fire_','frp_','straw_','station_327'))]
assert len(features)==37, features
def select_station(day):
 t=pd.Timestamp(day).normalize()
 rows=df[df.date.eq(t) & VALID_OBSERVATIONS]
 if rows.empty:
  raise ValueError('Không có dữ liệu PM2.5 hợp lệ vào ngày đã chọn. Không thể dự báo ngày kế tiếp.')
 # If coverage overlaps, prefer more observed hours, then stable station ID.
 return int(rows.sort_values(['observed_hours','station_id'],ascending=[False,True]).iloc[0].station_id)

def models(p):
 return {'OLS':OLSRegressor(),'Ridge':RidgeSVD(alpha=p['ridge_lambda']),'Lasso':ElasticNetCD(alpha=p['lasso_lambda'],l1_ratio=1.,normalize=False),'Elastic Net':ElasticNetCD(alpha=p['enet_lambda'],l1_ratio=.5,normalize=False)}
@lru_cache(maxsize=64)
def predict(sid,day):
 src=df[df.station_id==sid]; log=[]
 t,train,x,pers=_d4_prepare_latest_inputs(src,features,sid,log,requested_origin=pd.Timestamp(day),allow_gap=0)
 train=train.sort_values('date').reset_index(drop=True); X=train[features].to_numpy(float); y=train.target_pm25_t1.to_numpy(float)
 p,scores=_d4_reselect_lambdas_by_past_only(train,features,sid)
 n=train.date.nunique(); start=max(18,int(n*.5)); step=max(3,(n-start)//7)
 errors={k:[] for k in [*models(p),'Persistence','Climatology']}
 for a,b,o in date_based_rolling_origin_splits(train.date,start,step,step):
  a=a[pd.to_datetime(train.loc[a,'target_date']).le(o).to_numpy()]
  if len(a)<15 or not len(b):continue
  mu,sd=_fit_standardizer(X[a]); xa=_apply_standardizer(X[a],mu,sd); xb=_apply_standardizer(X[b],mu,sd)
  pr={k:m.fit(xa,y[a]).predict(xb) for k,m in models(p).items()}
  pr['Persistence']=train.loc[b,'pm25_target_observed'].to_numpy(float)
  months=pd.to_datetime(train.target_date).dt.month.to_numpy(); pr['Climatology']=np.array([y[a][months[a]==m].mean() if (months[a]==m).any() else y[a].mean() for m in months[b]])
  for k,v in pr.items(): errors[k].append(float(np.mean((y[b]-v)**2)))
 rmse={k:float(np.sqrt(np.mean(v))) for k,v in errors.items() if v and np.isfinite(v).all()}
 if not rmse:
  raise ValueError('Không đủ kết quả kiểm định để chọn mô hình dự báo.')
 best=min(rmse,key=rmse.get)
 mu,sd=_fit_standardizer(X); t1=t+pd.Timedelta(days=1)
 if best=='Persistence': val=pers
 elif best=='Climatology':
  m=pd.to_datetime(train.target_date).dt.month.eq(t1.month); val=float(train.loc[m,'target_pm25_t1'].mean() if m.any() else y.mean())
 else: val=float(models(p)[best].fit(_apply_standardizer(X,mu,sd),y).predict(_apply_standardizer(x,mu,sd))[0])
 if not np.isfinite(val) or val<0: raise ValueError('Dự báo không hợp lệ về mặt vật lý.')
 val=round(val,2); aqi=int(compute_vn_aqi_pm25(val)); return dict(day=t1.strftime('%d/%m/%Y'),origin=t.strftime('%d/%m/%Y'),model=best,value=val,aqi=aqi,level=classify_vn_aqi_level(aqi),rmse=round(rmse[best],2),samples=len(train),filled=len(log))

LEVELS=[
('Tốt','0–50','#00e400','#142b18','Nguy cơ thấp với đa số người.', 'Có thể đi bộ, tập thể dục và sinh hoạt ngoài trời bình thường. Nếu có bệnh tim hoặc phổi, tiếp tục tuân thủ kế hoạch điều trị.'),
('Trung bình','51–100','#ffff00','#403900','Một số người đặc biệt nhạy cảm có thể bị ho, kích ứng hoặc khó chịu khi gắng sức lâu ngoài trời.', 'Người khỏe mạnh có thể sinh hoạt bình thường. Nhóm nhạy cảm nên giảm cường độ hoặc thời gian tập nếu có triệu chứng; chọn đường ít xe, nghỉ giữa các đợt vận động.'),
('Kém','101–150','#ff7e00','#321800','Nhóm nhạy cảm có nguy cơ tăng triệu chứng hô hấp hoặc tim mạch.', 'Nhóm nhạy cảm nên giảm hoạt động kéo dài hoặc gắng sức ngoài trời, chuyển tập luyện vào nơi có không khí sạch. Người khác nên nghỉ nếu ho hoặc khó chịu. Khi phải ra ngoài, cân nhắc khẩu trang N95/KN95 vừa khít nếu phù hợp.'),
('Xấu','151–200','#ff0000','#ffffff','Mọi người có thể bị ảnh hưởng; nhóm nhạy cảm có nguy cơ cao hơn.', 'Mọi người giảm vận động mạnh hoặc kéo dài ngoài trời; nhóm nhạy cảm nên tránh các hoạt động đó. Đóng cửa khi không khí ngoài trời ô nhiễm hơn, dùng máy lọc HEPA nếu có, tránh khói thuốc và đốt nhang. Nếu phải ra ngoài, cân nhắc N95/KN95 vừa khít.'),
('Rất xấu','201–300','#8f3f97','#ffffff','Nguy cơ ảnh hưởng sức khỏe cao ở mọi người, đặc biệt nhóm nhạy cảm.', 'Hoãn tập thể dục và công việc gắng sức ngoài trời; nhóm nhạy cảm tránh ra ngoài nếu có thể. Ưu tiên phòng có không khí sạch, lọc HEPA; hạn chế nguồn khói trong nhà. Nếu bắt buộc ra ngoài, rút ngắn thời gian và dùng N95/KN95 vừa khít nếu phù hợp.'),
('Nguy hại','301–500','#7e0023','#ffffff','Nguy cơ sức khỏe rất cao đối với toàn bộ dân cư.', 'Tránh hoạt động thể lực ngoài trời; ở nơi có không khí sạch nếu có thể. Hoãn việc ra ngoài không thiết yếu, theo dõi cảnh báo chính thức. Nếu bắt buộc ra ngoài, giảm thời gian tiếp xúc và dùng N95/KN95 vừa khít nếu phù hợp.')]

def compare(sid, day, r):
 target=pd.Timestamp(day)+pd.Timedelta(days=1)
 rows=df[df.station_id.eq(sid) & df.date.eq(target) & VALID_OBSERVATIONS]
 if rows.empty:return None
 row=rows.iloc[-1]; actual=float(row.pm25_target_observed)
 if not np.isfinite(actual):return None
 aqi=int(compute_vn_aqi_pm25(actual)); hours=int(row.observed_hours)
 return dict(value=actual,aqi=aqi,level=classify_vn_aqi_level(aqi),hours=hours,error=abs(r['value']-actual),signed=r['value']-actual,pct=abs(r['value']-actual)/actual*100 if actual>0 else None)

WEATHER=read_csv_snapshot('weather_daily.csv')
if (LIVE_DIR / 'weather_daily_live.csv').is_file():  # khí tượng ngày mới; cùng ngày thì giữ bản đủ giờ hơn
    WEATHER = pd.concat([WEATHER, pd.read_csv(LIVE_DIR / 'weather_daily_live.csv').round(3)], ignore_index=True).sort_values('hours', ascending=False, kind='stable').drop_duplicates(['station_id', 'date'], keep='first').sort_values(['station_id', 'date']).reset_index(drop=True)
def weather_for(sid, day):
 t=pd.Timestamp(day)
 out=[]
 for label, date in [('Ngày dự báo t+1',t+pd.Timedelta(days=1)),('Ngày đầu vào t',t),('Khí tượng lịch sử t−7',t-pd.Timedelta(days=7))]:
  rows=WEATHER[(WEATHER.station_id==sid)&(WEATHER.date==date.strftime('%Y-%m-%d'))]
  v=None if rows.empty else rows.iloc[0].to_dict()
  if v is not None:
   v={k:(None if pd.isna(x) else x) for k,x in v.items()}
  out.append(dict(label=label,date=date.strftime('%d/%m/%Y'),data=v))
 return out

HTML=Path(__file__).with_name('index.html').read_text(encoding='utf-8')
STATIONS = {7440: 'US Diplomatic Post: Ho Chi Minh City', 3276359: 'CMT8 (AirGradient)'}
MIN_DATE = df.loc[VALID_OBSERVATIONS, 'date'].min().date().isoformat()
MAX_DATE = df.loc[VALID_OBSERVATIONS, 'date'].max().date().isoformat()

DEMO_DAY = '2026-11-22'
DEMO_RESULT = json.loads(Path(__file__).with_name('demo_forecast.json').read_text(encoding='utf-8'))
FORECAST_WORKER = ThreadPoolExecutor(max_workers=1)
FORECAST_JOBS = {}
FORECAST_LOCK = Lock()


def forecast_for_day(day, submit):
    sid = select_station(day)
    if day == DEMO_DAY:
        return sid, DEMO_RESULT
    with FORECAST_LOCK:
        job = FORECAST_JOBS.get(day)
        if job is None:
            if not submit:
                raise ValueError('Lượt dự báo đã hết hạn. Hãy bấm dự báo để chạy lại.')
            if sum(not task.done() for task in FORECAST_JOBS.values()) >= 4:
                raise ValueError('Máy chủ đang xử lý nhiều dự báo. Hãy thử lại sau.')
            if len(FORECAST_JOBS) >= 64:
                oldest_done = next(key for key, task in FORECAST_JOBS.items() if task.done())
                FORECAST_JOBS.pop(oldest_done)
            job = FORECAST_WORKER.submit(predict, sid, day)
            FORECAST_JOBS[day] = job
    if not job.done():
        return sid, None
    return sid, job.result()



@app.route('/', methods=['GET', 'POST'])
def home():
    day = DEMO_DAY
    result = error = actual = station = None
    weather = []
    status = 200
    pending = False
    submitted = request.method == 'POST'
    if submitted or 'forecast' in request.args:
        day = request.form.get('day', '') if submitted else request.args.get('forecast', '')
        try:
            canonical = date.fromisoformat(day).isoformat()
            if canonical != day or not MIN_DATE <= day <= MAX_DATE:
                raise ValueError
        except ValueError:
            error = 'Hãy chọn ngày theo định dạng hợp lệ, trong phạm vi dữ liệu hiển thị.'
            day = ''
            status = 400
        else:
            try:
                sid, result = forecast_for_day(day, submitted)
                if submitted:
                    return redirect(url_for('home', forecast=day), code=303)
                pending = result is None
                if result is not None:
                    actual = compare(sid, day, result)
                    weather = weather_for(sid, day)
                    station = STATIONS.get(sid, str(sid))
            except ValueError as exc:
                error = str(exc)
                result = None
                status = 422
            except Exception:
                app.logger.exception('Forecast failed for %s', day)
                error = 'Hệ thống gặp lỗi khi tính dự báo. Vui lòng thử lại.'
                result = None
                status = 500
    palette = {level[0]: level for level in LEVELS}
    return render_template_string(
        HTML, day=day, r=result, error=error, actual=actual, levels=LEVELS,
        palette=palette, weather=weather, station=station,
        min_date=MIN_DATE, max_date=MAX_DATE, pending=pending,
    ), status, {'Cache-Control': 'private, no-store'}


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=8000)
