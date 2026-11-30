import os,tempfile,sys,io
from pathlib import Path
os.environ['ADMIN_PASSWORD']='test-password-123456'
os.environ['SESSION_SECRET']='test-secret-'*5
os.environ.pop('DATABASE_URL',None);os.environ.pop('RENDER',None)
tmp=tempfile.TemporaryDirectory();os.environ['SQLITE_PATH']=str(Path(tmp.name)/'test.sqlite3')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import app
from fastapi.testclient import TestClient
from openpyxl import Workbook

def test_full_cycle():
    admin=TestClient(app); team=TestClient(app); other=TestClient(app)
    assert admin.get('/api/state').status_code==401
    assert admin.post('/api/login',json={'role':'admin','code':'test-password-123456'}).status_code==200
    c=admin.post('/api/cohorts',json={'name':'November','teams':7,'rounds':8}).json()['id']
    c2=admin.post('/api/cohorts',json={'name':'December','teams':7,'rounds':6}).json()['id']
    data=admin.get('/api/cohorts/'+c).json(); assert len(data['teams'])==7
    assert len(admin.get('/api/cohorts/'+c2).json()['teams'])==7
    t=data['teams'][0]; assert team.post('/api/login',json={'role':'team','code':t['code']}).status_code==200
    assert team.get('/api/cohorts/'+c).status_code==403
    assert team.get('/api/state').json()['team']['id']==t['id']
    assert 'code' not in team.get('/api/state').json()['team']
    assert team.put('/api/team/plan',json={'ambition':'Growth','objectives':'Profit'}).status_code==200
    def phase(p,n=1):assert admin.put('/api/cohorts/'+c+'/phase',json={'phase':p,'round':n}).status_code==200
    d={'decisions':[{'lever':'Training','diagnosis':'Weak conversion','action':'Train','theory':'Skills','expected':'Higher sales','confidence':65}],'target_revenue':100000,'target_profit':5000}
    assert team.put('/api/team/round/1/decision',json=d).status_code==409
    phase('decision'); assert team.put('/api/team/round/1/decision',json=d).status_code==200
    assert team.put('/api/team/plan',json={'ambition':'Changed','objectives':'Profit'}).status_code==409
    phase('review'); assert team.put('/api/team/round/1/decision',json=d).status_code==409
    w=Workbook();w.active.append(['Revenue ($)',100000]);w.active.append(['Net profit ($)',-500]);buf=io.BytesIO();w.save(buf)
    j=team.post('/api/import',files={'file':('result.xlsx',buf.getvalue(),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')}); assert j.status_code==200,j.text
    assert j.json()['sheets'][0]['rows'][0]['cells'][1]['v']==100000
    assert team.get('/api/template').status_code==200
    review={'metrics':{'revenue':100000,'profit':-500,'forecast':125000,'headcount':8},'gap':'Profit low','explanation':'Training costs','alternatives':'Seasonality','learning':'Trade-offs','next_action':'Monitor'}
    assert team.put('/api/team/round/1/review',json=review).status_code==200
    phase('decision');assert team.put('/api/team/round/1/decision',json=d).status_code==409
    assert admin.put(f'/api/teams/{t["id"]}/round/1/feedback',json={'comment':'Review costs','score':80}).status_code==200
    assert team.get('/api/state').json()['team']['entries'][0]['feedback']['score']==80
    phase('final');p={'skills':[{'level':3,'evidence':'Round 1'}]*6,'mistake':'Forecast','transfer':'Plan','priority':'Coaching'}
    assert team.put('/api/team/portfolio',json=p).status_code==200
    assert admin.get('/api/cohorts/'+c+'/export').status_code==200
    t2=admin.get('/api/cohorts/'+c2).json()['teams'][0]
    other.post('/api/login',json={'role':'team','code':t2['code']}); assert other.get('/api/state').json()['team']['entries']==[]
    assert other.put('/api/teams/'+t['id']+'/round/1/feedback',json={'comment':'bad'}).status_code==403
    assert team.post('/api/logout').status_code==200;assert team.get('/api/state').status_code==401
