from fastapi import Depends,HTTPException
from fastapi.responses import HTMLResponse
from jinja2 import Environment,FileSystemLoader,select_autoescape
from lab2.common import ROOT,app_for,identity,call,PORTS
from lab2.schemas import Credentials, Profile, Question, Feedback
app=app_for('gateway')
views=Environment(loader=FileSystemLoader(ROOT/'gateway'/'templates'),autoescape=select_autoescape())
@app.get('/',response_class=HTMLResponse,include_in_schema=False)
def index(): return views.get_template('index.html').render()
@app.get('/ready')
def ready(): return {'status':'ready'}
@app.get('/api/status')
def status():
    result={}
    for name in PORTS:
        if name=='gateway': continue
        try: call(name,'GET','/health',timeout=1); result[name]='online'
        except HTTPException: result[name]='offline'
    return result
@app.post('/api/auth/register',status_code=201)
def register(body:Credentials): return call('auth','POST','/register',data=body.model_dump())
@app.post('/api/auth/login')
def login(body:Credentials): return call('auth','POST','/login',data=body.model_dump())
@app.get('/api/users/me')
def me(u=Depends(identity)): return call('user','GET','/me',token=u['token'])
@app.put('/api/users/me')
def update(body:Profile,u=Depends(identity)): return call('user','PUT','/me',token=u['token'],data=body.model_dump())
@app.post('/api/rag/ask')
def ask(body:Question,u=Depends(identity)): return call('rag','POST','/ask',token=u['token'],data=body.model_dump(),timeout=360)
@app.get('/api/documents')
def documents(u=Depends(identity)): return call('documents','GET','/documents',token=u['token'])
@app.post('/api/documents/refresh')
def refresh(u=Depends(identity)): return call('documents','POST','/documents/refresh',token=u['token'],timeout=520)
@app.get('/api/history')
def history(u=Depends(identity)): return call('history','GET','/entries',token=u['token'])
@app.get('/api/history/{id}')
def get_history(id:str,u=Depends(identity)): return call('history','GET','/entries/'+id,token=u['token'])
@app.post('/api/feedback')
def rate(body:Feedback,u=Depends(identity)): return call('feedback','POST','/ratings',token=u['token'],data=body.model_dump())
@app.get('/api/feedback')
def ratings(u=Depends(identity)): return call('feedback','GET','/ratings',token=u['token'])
