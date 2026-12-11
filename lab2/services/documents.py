import json,hashlib,shutil,sys,threading
from pathlib import Path
from fastapi import Depends,HTTPException
from lab2.common import ROOT,RUNTIME,app_for,identity,internal
LAB1=ROOT.parent/'lab1'
app=app_for('documents')
class DocumentRepository:
    def __init__(self):
        self.root=RUNTIME/'documents'; self.raw=self.root/'data'/'raw'; self.raw.mkdir(parents=True,exist_ok=True)
        self.lock=threading.Lock()
        if not list(self.raw.glob('*.json')):
            for p in (LAB1/'data'/'raw').glob('*.json'): shutil.copy2(p,self.raw/p.name)
        if (LAB1/'configs'/'sources.json').exists():
            (self.root/'configs').mkdir(exist_ok=True); shutil.copy2(LAB1/'configs'/'sources.json',self.root/'configs'/'sources.json')
    def corpus(self):
        with self.lock: docs=[json.loads(p.read_text(encoding='utf-8')) for p in sorted(self.raw.glob('*.json'))]
        return {'revision':hashlib.sha256(json.dumps(docs,sort_keys=True).encode()).hexdigest(),'documents':docs}
    def refresh(self):
        sys.path.insert(0,str(LAB1)) if str(LAB1) not in sys.path else None
        from src import grabber
        with self.lock:
            grabber.ROOT=self.root
            return grabber.collect()
repo=DocumentRepository()
class DocumentService:
    def __init__(self,r): self.repo=r
    def list(self): return [{k:d[k] for k in ('document_id','url','title','updated_at')} for d in self.repo.corpus()['documents']]
    def refresh(self): return self.repo.refresh()
def service(): return DocumentService(repo)
@app.get('/ready')
def ready():
    if not repo.corpus()['documents']: raise HTTPException(503,'No documents; run lab1 grabber')
    return {'status':'ready'}
@app.get('/documents')
def documents(u=Depends(identity),s:DocumentService=Depends(service)): return s.list()
@app.get('/internal/corpus',dependencies=[Depends(internal)])
def corpus(): return repo.corpus()
@app.post('/documents/refresh')
def refresh(u=Depends(identity),s:DocumentService=Depends(service)): return s.refresh()
