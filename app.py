"""SalesManLab: independent teaching companion for Sim-u-sell."""
import os, json, sqlite3, secrets, hmac, csv, io, math, zipfile, time, threading
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone
from fastapi import FastAPI, Request, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from itsdangerous import URLSafeTimedSerializer, BadSignature
from openpyxl import load_workbook, Workbook

ROOT=Path(__file__).parent
DB=os.getenv('DATABASE_URL','')
PASSWORD=os.getenv('ADMIN_PASSWORD','')
SECRET=os.getenv('SESSION_SECRET','')
PROD=bool(os.getenv('RENDER')) or bool(DB)
if not PASSWORD or len(PASSWORD)<12 or len(SECRET)<32:
    raise RuntimeError('Set ADMIN_PASSWORD (12+ characters) and SESSION_SECRET (32+ characters).')
if os.getenv('RENDER') and not DB:
    raise RuntimeError('DATABASE_URL is required on Render; never use ephemeral storage there.')
signer=URLSafeTimedSerializer(SECRET,salt='salesmanlab-v1')
app=FastAPI(title='SalesManLab',docs_url=None,redoc_url=None,openapi_url=None)
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
FIELDS=[('revenue','Revenue ($)'),('profit','Net profit ($)'),('volume','Sales volume (units)'),('forecast','Sales forecast ($)'),('headcount','Sales force size'),('share','Market share (%)'),('sales_cost','Sales force costs ($)'),('gross_profit','Gross profit ($)'),('rank','Profit rank'),('hr','Employee satisfaction (reported scale)'),('customer','Customer satisfaction (reported scale)')]
SKILLS=['Diagnosis','Sales force organisation','Recruitment & retention','Motivation & compensation','Coaching & development','Performance control']
LEVERS=['Forecasting','Compensation','Sales contests','Recognition','Supervision','Account selection','Training','Territory design','Hiring / firing','Sales analytics']

def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def dumps(x): return json.dumps(x,ensure_ascii=False,allow_nan=False)
def loads(x): return json.loads(x) if x else {}
@contextmanager
def conn():
    if DB:
        import psycopg
        from psycopg.rows import dict_row
        c=psycopg.connect(DB,row_factory=dict_row)
    else:
        c=sqlite3.connect(os.getenv('SQLITE_PATH',str(ROOT/'local.sqlite3')),timeout=15); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON')
    try:
        yield c; c.commit()
    except Exception:
        c.rollback(); raise
    finally: c.close()
def q(c,sql,args=()): return c.execute(sql.replace('?', '%s') if DB else sql,args)
def rows(c,sql,args=()): return [dict(x) for x in q(c,sql,args).fetchall()]
def one(c,sql,args=()):
    r=q(c,sql,args).fetchone(); return dict(r) if r else None

def init():
    with conn() as c:
        for s in [
          'CREATE TABLE IF NOT EXISTS cohorts (id TEXT PRIMARY KEY, name TEXT NOT NULL, rounds INTEGER NOT NULL, phase TEXT NOT NULL, current_round INTEGER NOT NULL, created TEXT NOT NULL)',
          'CREATE TABLE IF NOT EXISTS teams (id TEXT PRIMARY KEY, cohort TEXT NOT NULL REFERENCES cohorts(id), name TEXT NOT NULL, code TEXT UNIQUE NOT NULL, plan TEXT NOT NULL DEFAULT \'{}\', portfolio TEXT NOT NULL DEFAULT \'{}\')',
          'CREATE TABLE IF NOT EXISTS entries (team TEXT NOT NULL REFERENCES teams(id), round INTEGER NOT NULL, decision TEXT NOT NULL DEFAULT \'{}\', review TEXT NOT NULL DEFAULT \'{}\', feedback TEXT NOT NULL DEFAULT \'{}\', PRIMARY KEY(team,round))']:
            q(c,s)
init()

def auth(r,admin=False):
    try: u=signer.loads(r.cookies.get('sml_session',''),max_age=60*60*12)
    except BadSignature: raise HTTPException(401,'Please sign in.')
    if admin and u.get('role')!='admin': raise HTTPException(403,'Instructor access required.')
    return u

def team_auth(r,c,lock=False):
    u=auth(r)
    if u.get('role')!='team': raise HTTPException(403,'Team access required.')
    t=one(c,'SELECT * FROM teams WHERE id=?',(u['id'],))
    if not t: raise HTTPException(401,'Team not found.')
    co=one(c,'SELECT * FROM cohorts WHERE id=?'+(' FOR UPDATE' if DB and lock else ''),(t['cohort'],)); return t,co

def session(r,u):
    resp=JSONResponse({'role':u['role']}); resp.set_cookie('sml_session',signer.dumps(u),httponly=True,secure=PROD,samesite='strict',max_age=43200,path='/'); return resp
@app.middleware('http')
async def security(request,call_next):
    if request.method not in ('GET','HEAD','OPTIONS'):
        from urllib.parse import urlparse
        origin=request.headers.get('origin')
        if origin and urlparse(origin).netloc!=request.headers.get('host'):
            return JSONResponse({'detail':'Cross-origin request denied.'},status_code=403)
        if request.headers.get('sec-fetch-site')=='cross-site': return JSONResponse({'detail':'Cross-site request denied.'},status_code=403)
        try:
            if int(request.headers.get('content-length','0'))>8_000_000: return JSONResponse({'detail':'Upload too large (8 MB limit).'},status_code=413)
        except ValueError: return JSONResponse({'detail':'Invalid request.'},status_code=400)
    resp=await call_next(request)
    resp.headers['Cache-Control']='no-store'; resp.headers['X-Content-Type-Options']='nosniff'; resp.headers['X-Frame-Options']='DENY'; resp.headers['Referrer-Policy']='no-referrer'
    resp.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    return resp
@app.get('/')
def index(): return HTMLResponse((ROOT/'static/index.html').read_text())
@app.get('/health')
def health(): return {'status':'ok'}
LOGIN_ATTEMPTS={}
LOGIN_LOCK=threading.Lock()
@app.post('/api/login')
async def login(r:Request):
    b=await r.json(); code=str(b.get('code','')).strip()
    key=(r.client.host if r.client else 'unknown',str(b.get('role',''))[:12]); stamp=time.monotonic()
    with LOGIN_LOCK:
        if len(LOGIN_ATTEMPTS)>1000:
            for k in list(LOGIN_ATTEMPTS):
                if not LOGIN_ATTEMPTS[k] or stamp-LOGIN_ATTEMPTS[k][-1]>300:LOGIN_ATTEMPTS.pop(k,None)
        recent=[t for t in LOGIN_ATTEMPTS.get(key,[]) if stamp-t<300]
        if len(recent)>=25:raise HTTPException(429,'Too many sign-in attempts. Try again in five minutes.')
        LOGIN_ATTEMPTS[key]=recent
    if b.get('role')=='admin':
        if hmac.compare_digest(code,PASSWORD): return session(r,{'role':'admin'})
    elif b.get('role')=='team':
        with conn() as c:
            t=one(c,'SELECT id FROM teams WHERE code=?',(code.upper(),))
        if t:return session(r,{'role':'team','id':t['id']})
    with LOGIN_LOCK: LOGIN_ATTEMPTS.setdefault(key,[]).append(stamp)
    raise HTTPException(401,'Invalid access code or password.')
@app.post('/api/logout')
def logout():
    r=JSONResponse({'ok':True}); r.delete_cookie('sml_session',path='/'); return r

def safe_text(v,limit=4000):
    if not isinstance(v,str): raise HTTPException(422,'Text expected.')
    if len(v)>limit: raise HTTPException(422,f'Text exceeds {limit} characters.')
    return v.strip()
def number(v,key):
    if v is None or v=='':return None
    if isinstance(v,bool): raise HTTPException(422,f'Invalid {key}.')
    try: x=float(v)
    except (ValueError,TypeError): raise HTTPException(422,f'Invalid {key}.')
    if not math.isfinite(x) or abs(x)>1e15: raise HTTPException(422,f'Invalid {key}.')
    if key not in ('profit','gross_profit') and x<0: raise HTTPException(422,f'{key} cannot be negative.')
    if key in ('headcount','rank','volume') and x!=int(x): raise HTTPException(422,f'{key} must be a whole number.')
    if key in ('share','confidence') and x>100: raise HTTPException(422,f'{key} must be at most 100.')
    if key=='rank' and x<1: raise HTTPException(422,'Rank must be at least 1.')
    return x

def text_fields(b,keys):return {k:safe_text(b.get(k,'')) for k in keys}
def decoded(e):
    return {**e,**{k:loads(e[k]) for k in ('decision','review','feedback')}}
def data_for(c,t,include_code=False):
    return {'id':t['id'],'name':t['name'],**({'code':t['code']} if include_code else {}),'plan':loads(t['plan']),'portfolio':loads(t['portfolio']),'entries':[decoded(e) for e in rows(c,'SELECT * FROM entries WHERE team=? ORDER BY round',(t['id'],))]}
@app.get('/api/state')
def state(r:Request):
    u=auth(r)
    with conn() as c:
        if u['role']=='admin':return {'role':'admin','cohorts':rows(c,'SELECT * FROM cohorts ORDER BY created DESC')}
        t,co=team_auth(r,c); return {'role':'team','cohort':co,'team':data_for(c,t)}
@app.post('/api/cohorts')
async def create(r:Request):
    auth(r,True); b=await r.json(); name=safe_text(b.get('name',''),120)
    try: n=int(b.get('teams',7)); rounds_n=int(b.get('rounds',8))
    except (ValueError,TypeError):raise HTTPException(422,'Invalid count.')
    if not name or not 1<=n<=30 or not 1<=rounds_n<=24:raise HTTPException(422,'Enter a name, 1–30 teams and 1–24 rounds.')
    cid=secrets.token_hex(8)
    with conn() as c:
        q(c,'INSERT INTO cohorts VALUES (?,?,?,?,?,?)',(cid,name,rounds_n,'plan',1,now()))
        for i in range(n):q(c,'INSERT INTO teams (id,cohort,name,code) VALUES (?,?,?,?)',(secrets.token_hex(8),cid,f'Team {i+1}',secrets.token_hex(8).upper()))
    return {'id':cid}
@app.get('/api/cohorts/{cid}')
def cohort(r:Request,cid:str):
    auth(r,True)
    with conn() as c:
        co=one(c,'SELECT * FROM cohorts WHERE id=?',(cid,))
        if not co:raise HTTPException(404,'Cohort not found.')
        return {'cohort':co,'teams':[data_for(c,t,True) for t in rows(c,'SELECT * FROM teams WHERE cohort=? ORDER BY name',(cid,))]}
@app.put('/api/cohorts/{cid}/phase')
async def phase(r:Request,cid:str):
    auth(r,True); b=await r.json(); p=b.get('phase'); n=b.get('round')
    with conn() as c:
        co=one(c,'SELECT * FROM cohorts WHERE id=?',(cid,))
        if not co:raise HTTPException(404,'Cohort not found.')
        if p not in ('plan','decision','review','closed','final') or not isinstance(n,int) or not 1<=n<=co['rounds']:raise HTTPException(422,'Invalid round or phase.')
        q(c,'UPDATE cohorts SET phase=?,current_round=? WHERE id=?',(p,n,cid))
    return {'ok':True}
@app.put('/api/teams/{tid}/name')
async def rename(r:Request,tid:str):
    auth(r,True); b=await r.json(); name=safe_text(b.get('name',''),100)
    if not name:raise HTTPException(422,'Name required.')
    with conn() as c:q(c,'UPDATE teams SET name=? WHERE id=?',(name,tid))
    return {'ok':True}
@app.put('/api/team/plan')
async def plan(r:Request):
    b=await r.json(); d=text_fields(b,['ambition','priorities','organisation','people','investment','risks','objectives'])
    if not d['ambition'] or not d['objectives']:raise HTTPException(422,'Ambition and objectives are required.')
    with conn() as c:
        t,co=team_auth(r,c,lock=True)
        if co['phase']!='plan':raise HTTPException(409,'The strategic plan is locked.')
        q(c,'UPDATE teams SET plan=? WHERE id=?',(dumps({**d,'saved_at':now()}),t['id']))
    return {'ok':True}
@app.put('/api/team/round/{n}/{kind}')
async def entry(r:Request,n:int,kind:str):
    b=await r.json()
    if kind not in ('decision','review'):raise HTTPException(404,'Unknown section.')
    with conn() as c:
        t,co=team_auth(r,c,lock=True)
        if co['current_round']!=n or co['phase']!=kind:raise HTTPException(409,'This round or phase is locked. Ask your instructor to reopen it.')
        old=one(c,'SELECT * FROM entries WHERE team=? AND round=?',(t['id'],n))
        if kind=='decision':
            ds=b.get('decisions',[])
            if not isinstance(ds,list) or not 1<=len(ds)<=3:raise HTTPException(422,'Record 1–3 key decisions.')
            out=[]
            for d in ds:
                if d.get('lever') not in LEVERS:raise HTTPException(422,'Choose a decision lever.')
                a=text_fields(d,['diagnosis','action','theory','expected']); a.update(lever=d['lever'],confidence=number(d.get('confidence'),'confidence'))
                if not all(a[k] for k in ('diagnosis','action','theory','expected')) or a['confidence'] is None:raise HTTPException(422,'Complete all fields for each decision.')
                out.append(a)
            d={'decisions':out,'strategy_change':safe_text(b.get('strategy_change','')),'target_revenue':number(b.get('target_revenue'),'revenue'),'target_profit':number(b.get('target_profit'),'profit')}
            if old and loads(old['review']):raise HTTPException(409,'A review already exists; the original decision record is preserved.')
        else:
            if not old or not loads(old['decision']):raise HTTPException(409,'No prior decision record. Ask the instructor to open the decision phase.')
            m=b.get('metrics',{}); m={k:number(m.get(k),k) for k,_ in FIELDS}
            if m['revenue'] is None or m['profit'] is None:raise HTTPException(422,'Revenue and net profit are required.')
            d=text_fields(b,['gap','explanation','alternatives','learning','next_action','people','source','scales'])
            if not all(d[k] for k in ('gap','explanation','alternatives','learning','next_action')):raise HTTPException(422,'Complete the five review questions.')
            if (m['hr'] is not None or m['customer'] is not None) and not d['scales']:raise HTTPException(422,'Specify the satisfaction scale and report definition.')
            checkpoint=b.get('checkpoint') or {}
            skill=checkpoint.get('skill',''); level=checkpoint.get('level'); evidence=safe_text(checkpoint.get('evidence',''))
            if skill or level is not None or evidence:
                if skill not in SKILLS or not isinstance(level,int) or not 1<=level<=5 or not evidence:raise HTTPException(422,'Complete skill, level and evidence, or leave checkpoint blank.')
                d['checkpoint']={'skill':skill,'level':level,'evidence':evidence}
            d.update(metrics=m)
        d['saved_at']=now()
        q(c,'INSERT INTO entries (team,round) VALUES (?,?) ON CONFLICT(team,round) DO NOTHING',(t['id'],n))
        q(c,f'UPDATE entries SET {kind}=? WHERE team=? AND round=?',(dumps(d),t['id'],n))
    return {'ok':True}
@app.put('/api/team/portfolio')
async def portfolio(r:Request):
    b=await r.json(); d=text_fields(b,['mistake','transfer','priority']); skills=b.get('skills',[])
    if len(skills)!=6:raise HTTPException(422,'Six competencies required.')
    out=[]
    for s in skills:
        level=s.get('level'); evidence=safe_text(s.get('evidence',''))
        if not isinstance(level,int) or not 1<=level<=5 or not evidence:raise HTTPException(422,'Each competency requires a level and evidence.')
        out.append({'level':level,'evidence':evidence})
    if not all(d.values()):raise HTTPException(422,'Complete the final reflection.')
    with conn() as c:
        t,co=team_auth(r,c,lock=True)
        if co['phase']!='final':raise HTTPException(409,'The final portfolio is not open.')
        q(c,'UPDATE teams SET portfolio=? WHERE id=?',(dumps({**d,'skills':out,'saved_at':now()}),t['id']))
    return {'ok':True}
@app.put('/api/teams/{tid}/round/{n}/feedback')
async def feedback(r:Request,tid:str,n:int):
    auth(r,True); b=await r.json(); d=text_fields(b,['comment','strength','improvement']); score=number(b.get('score'),'confidence')
    with conn() as c:
        e=one(c,'SELECT * FROM entries WHERE team=? AND round=?',(tid,n))
        if not e:raise HTTPException(404,'No entry for this round.')
        q(c,'UPDATE entries SET feedback=? WHERE team=? AND round=?',(dumps({**d,'score':score,'saved_at':now()}),tid,n))
    return {'ok':True}
@app.post('/api/import')
async def import_xlsx(r:Request,file:UploadFile=File(...)):
    with conn() as c:team_auth(r,c)
    if not file.filename.lower().endswith('.xlsx'):raise HTTPException(422,'Choose an .xlsx workbook (save legacy .xls as .xlsx first).')
    raw=await file.read(8_000_001)
    if len(raw)>8_000_000:raise HTTPException(413,'Workbook too large.')
    try:
        z=zipfile.ZipFile(io.BytesIO(raw))
        if len(z.infolist())>5000 or sum(i.file_size for i in z.infolist())>60_000_000:raise ValueError('Workbook expands beyond safety limit.')
        w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True,keep_links=False)
        sheets=[]; remaining=20000
        for s in w.worksheets[:25]:
            cells=[]
            for i,row in enumerate(s.iter_rows(min_row=1,max_row=min(s.max_row or 2000,2000),max_col=min(s.max_column or 100,100),values_only=True),1):
                vals=[{'c':j,'v':v if isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) else str(v)[:500]} for j,v in enumerate(row,1) if v is not None]
                if vals:
                    cells.append({'r':i,'cells':vals[:remaining]});remaining-=min(len(vals),remaining)
                if remaining<=0:break
            sheets.append({'name':s.title,'rows':cells,'truncated':(s.max_row or 0)>2000 or (s.max_column or 0)>100 or remaining<=0})
            if remaining<=0:break
        w.close()
    except Exception:raise HTTPException(422,'Unable to read this workbook. Check that it is a valid, unencrypted .xlsx file with cached values.')
    return {'filename':Path(file.filename).name,'sheets':sheets}
@app.get('/api/template')
def template(r:Request):
    auth(r); w=Workbook(); s=w.active;s.title='Team results';s.append(['Metric','Value']);
    for k,label in FIELDS:s.append([label,None])
    s.column_dimensions['A'].width=52;s.column_dimensions['B'].width=20
    out=io.BytesIO();w.save(out);return Response(out.getvalue(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="team-results-template.xlsx"'})
def csvsafe(v):
    if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')):return "'"+v
    return v
@app.get('/api/cohorts/{cid}/export')
def export(r:Request,cid:str):
    data=cohort(r,cid); out=io.StringIO(); w=csv.writer(out)
    w.writerow(['Cohort','Team','Round']+[k for k,_ in FIELDS]+['Decision','Review','Instructor feedback','Plan','Portfolio'])
    for t in data['teams']:
        for e in t['entries'] or [{'round':'','decision':{},'review':{},'feedback':{}}]:
            m=e['review'].get('metrics',{});w.writerow([csvsafe(v) for v in [data['cohort']['name'],t['name'],e['round']]+[m.get(k,'') for k,_ in FIELDS]+[dumps(e[k]) for k in ('decision','review','feedback')]+[dumps(t['plan']),dumps(t['portfolio'])]])
    return Response('\ufeff'+out.getvalue(),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename="cohort-export.csv"'})
