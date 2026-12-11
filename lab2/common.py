import contextvars, datetime, json, logging, os, sqlite3, time, uuid
from pathlib import Path
from contextlib import contextmanager
import httpx, jwt
from fastapi import FastAPI, HTTPException, Request, Depends, Header
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

ROOT=Path(__file__).resolve().parent
RUNTIME=Path(os.getenv('PAD_RUNTIME',str(ROOT/'.runtime')))
RUNTIME.mkdir(parents=True,exist_ok=True)
PORTS={'auth':8001,'user':8002,'rag':8003,'documents':8004,'history':8005,'feedback':8006,'gateway':8000}
RID=contextvars.ContextVar('request_id',default='-')
logging.basicConfig(level=logging.INFO,format='%(message)s')
logging.getLogger('httpx').setLevel(logging.WARNING)

def setting(name):
    val=os.getenv(name)
    if not val: raise RuntimeError(f'Missing {name}; use python -m lab2.start')
    return val

def log(service,level,message):
    logging.getLogger(service).log(level,json.dumps({'timestamp':datetime.datetime.now(datetime.timezone.utc).isoformat(),'service':service,'level':logging.getLevelName(level),'request_id':RID.get(),'message':message}))

def app_for(service):
    app=FastAPI(title=f'PAD {service} service',version='1.0')
    @app.middleware('http')
    async def logging_middleware(request:Request,call_next):
        token=RID.set(request.headers.get('x-request-id') or uuid.uuid4().hex)
        start=time.perf_counter()
        try:
            response=await call_next(request)
        except Exception:
            log(service,logging.ERROR,'Unhandled request error')
            response=JSONResponse({'detail':'Internal server error'},status_code=500)
        response.headers['x-request-id']=RID.get()
        log(service,logging.INFO if response.status_code<400 else logging.WARNING,f'{request.method} {request.url.path} {response.status_code} {(time.perf_counter()-start)*1000:.1f}ms')
        RID.reset(token)
        return response
    @app.exception_handler(sqlite3.Error)
    async def db_error(request,exc):
        log(service,logging.ERROR,'Database operation failed')
        return JSONResponse({'detail':'Database unavailable'},status_code=503)
    @app.get('/health')
    def health(): return {'status':'ok','service':service}
    return app

class Repository:
    def __init__(self,name,ddl):
        self.path=RUNTIME/f'{name}.sqlite3'
        with self.connection() as db: db.executescript(ddl)
    @contextmanager
    def connection(self):
        db=sqlite3.connect(self.path,timeout=5)
        db.row_factory=sqlite3.Row
        try:
            db.execute('PRAGMA busy_timeout=5000')
            yield db
            db.commit()
        except Exception:
            db.rollback(); raise
        finally: db.close()
    def one(self,sql,args=()):
        with self.connection() as db:
            row=db.execute(sql,args).fetchone(); return dict(row) if row else None
    def all(self,sql,args=()):
        with self.connection() as db: return [dict(x) for x in db.execute(sql,args)]
    def write(self,sql,args=()):
        with self.connection() as db: return db.execute(sql,args).rowcount
    def ready(self): return self.one('SELECT 1 AS ok')

def db_ready(app,repo):
    @app.get('/ready')
    def ready(): repo.ready(); return {'status':'ready'}

bearer=HTTPBearer(auto_error=False)
def identity(credentials:HTTPAuthorizationCredentials=Depends(bearer)):
    if not credentials: raise HTTPException(401,'Bearer token required',headers={'WWW-Authenticate':'Bearer'})
    try:
        claims=jwt.decode(credentials.credentials,setting('PAD_JWT_SECRET'),algorithms=['HS256'],issuer='pad-auth',options={'require':['sub','exp','email']})
        return {**claims,'token':credentials.credentials}
    except jwt.InvalidTokenError: raise HTTPException(401,'Invalid or expired token')

def internal(x_internal_key:str=Header(default='')):
    import hmac
    if not hmac.compare_digest(x_internal_key,setting('PAD_INTERNAL_KEY')): raise HTTPException(403,'Internal service only')

def call(service,method,path,*,token=None,data=None,private=False,timeout=15):
    url=os.getenv(f'PAD_{service.upper()}_URL',f'http://127.0.0.1:{PORTS[service]}')
    headers={'x-request-id':RID.get()}
    if token: headers['Authorization']='Bearer '+token
    if private: headers['x-internal-key']=setting('PAD_INTERNAL_KEY')
    try:
        response=httpx.request(method,url+path,headers=headers,json=data,timeout=timeout)
    except httpx.TimeoutException: raise HTTPException(504,f'{service} timeout')
    except httpx.RequestError: raise HTTPException(503,f'{service} unavailable')
    if response.is_error:
        try: detail=response.json().get('detail',f'{service} error')
        except ValueError: detail=f'{service} error'
        raise HTTPException(response.status_code if response.status_code<500 else 503,detail)
    try: return response.json()
    except ValueError: raise HTTPException(502,f'{service} invalid response')
