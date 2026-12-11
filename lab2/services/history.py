import json,datetime,uuid
from fastapi import Depends, HTTPException
from pydantic import BaseModel,Field
from lab2.common import Repository,app_for,db_ready,identity,internal
app=app_for('history')
repo=Repository('history','CREATE TABLE IF NOT EXISTS history(id TEXT PRIMARY KEY,user_id TEXT NOT NULL,question TEXT NOT NULL,answer TEXT NOT NULL,sources TEXT NOT NULL,created TEXT NOT NULL)')
db_ready(app,repo)
class Entry(BaseModel):
    question:str=Field(min_length=1,max_length=2000)
    answer:str
    sources:list[dict]
class HistoryService:
    def __init__(self,repository): self.repo=repository
    def add(self,u,body):
        row=(uuid.uuid4().hex,u['sub'],body.question,body.answer,json.dumps(body.sources),datetime.datetime.now(datetime.timezone.utc).isoformat())
        self.repo.write('INSERT INTO history VALUES(?,?,?,?,?,?)',row); return self.get(u,row[0])
    def unpack(self,row): return {**row,'sources':json.loads(row['sources'])}
    def list(self,u): return [self.unpack(r) for r in self.repo.all('SELECT * FROM history WHERE user_id=? ORDER BY created DESC LIMIT 50',(u['sub'],))]
    def get(self,u,id):
        row=self.repo.one('SELECT * FROM history WHERE user_id=? AND id=?',(u['sub'],id))
        if not row: raise HTTPException(404,'History entry not found')
        return self.unpack(row)
def service(): return HistoryService(repo)
@app.post('/entries',status_code=201,dependencies=[Depends(internal)])
def add(body:Entry,u=Depends(identity),s:HistoryService=Depends(service)): return s.add(u,body)
@app.get('/entries')
def entries(u=Depends(identity),s:HistoryService=Depends(service)): return s.list(u)
@app.get('/entries/{id}')
def get(id:str,u=Depends(identity),s:HistoryService=Depends(service)): return s.get(u,id)
