import sys,threading,json,os,hashlib,shutil
from fastapi import Depends,HTTPException
from pydantic import BaseModel,Field
from lab2.common import ROOT,RUNTIME,app_for,identity,call
LAB1=ROOT.parent/'lab1'
app=app_for('rag')
from lab2.schemas import Question
class RagRepository:
    def __init__(self):
        self.root=RUNTIME/'rag'; self.raw=self.root/'data'/'raw'; self.raw.mkdir(parents=True,exist_ok=True)
        self.indexes=self.root/'data'/'indexes'; self.indexes.mkdir(exist_ok=True)
        for p in (LAB1/'data'/'indexes').glob('*.faiss'):
            if not (self.indexes/p.name).exists(): shutil.copy2(p,self.indexes/p.name)
        self.revision=None; self.retriever=None; self.lock=threading.Lock()
    def query(self,question):
        with self.lock:
            corpus=call('documents','GET','/internal/corpus',private=True,timeout=30)
            if not corpus['documents']: raise HTTPException(503,'No documents available')
            if str(LAB1) not in sys.path: sys.path.insert(0,str(LAB1))
            from src import preprocessing,retrieval,rag
            preprocessing.ROOT=self.root; retrieval.ROOT=self.root
            if self.revision!=corpus['revision'] or self.retriever is None:
                for p in self.raw.glob('*.json'): p.unlink()
                for d in corpus['documents']:
                    name=d['document_id'].strip('/').replace('/','__')+'.json'
                    (self.raw/name).write_text(json.dumps(d,ensure_ascii=False),encoding='utf-8')
                self.retriever=retrieval.Retriever(model=retrieval.ALT_MODEL)
                self.revision=corpus['revision']
            try: return rag.answer(self.retriever,question,k=5,use_reranker=False,threshold=.30,prompt='strict')
            finally: rag.flush()
repo=RagRepository()
class RagService:
    def __init__(self,r): self.repo=r
    def ask(self,u,body):
        result=self.repo.query(body.question)
        try:
            entry=call('history','POST','/entries',token=u['token'],private=True,data={'question':body.question,**result})
            return {**result,'history_id':entry['id'],'history_saved':True}
        except HTTPException as exc:
            if exc.status_code<500: raise
            return {**result,'history_id':None,'history_saved':False}
def service(): return RagService(repo)
@app.get('/ready')
def ready():
    call('documents','GET','/ready')
    import httpx
    from dotenv import dotenv_values
    settings=dotenv_values(LAB1/'.env')
    base=os.getenv('OLLAMA_URL') or settings.get('OLLAMA_URL') or 'http://127.0.0.1:11434'
    try:
        r=httpx.get(base.rstrip('/')+'/api/tags',timeout=3); r.raise_for_status()
    except httpx.HTTPError: raise HTTPException(503,'Ollama unavailable')
    return {'status':'ready'}
@app.post('/ask')
def ask(body:Question,u=Depends(identity),s:RagService=Depends(service)):
    return s.ask(u,body)
