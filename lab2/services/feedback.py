from fastapi import Depends
from pydantic import BaseModel,Field
from lab2.common import Repository,app_for,db_ready,identity,call
app=app_for('feedback')
repo=Repository('feedback','CREATE TABLE IF NOT EXISTS feedback(user_id TEXT NOT NULL,entry_id TEXT NOT NULL,rating INTEGER NOT NULL,comment TEXT NOT NULL,PRIMARY KEY(user_id,entry_id))')
db_ready(app,repo)
from lab2.schemas import Feedback
class FeedbackService:
    def __init__(self,repository): self.repo=repository
    def save(self,u,b):
        call('history','GET','/entries/'+b.entry_id,token=u['token'])
        self.repo.write('INSERT INTO feedback VALUES(?,?,?,?) ON CONFLICT(user_id,entry_id) DO UPDATE SET rating=excluded.rating,comment=excluded.comment',(u['sub'],b.entry_id,b.rating,b.comment))
        return self.repo.one('SELECT * FROM feedback WHERE user_id=? AND entry_id=?',(u['sub'],b.entry_id))
    def list(self,u): return self.repo.all('SELECT * FROM feedback WHERE user_id=?',(u['sub'],))
def service(): return FeedbackService(repo)
@app.post('/ratings')
def save(body:Feedback,u=Depends(identity),s:FeedbackService=Depends(service)): return s.save(u,body)
@app.get('/ratings')
def ratings(u=Depends(identity),s:FeedbackService=Depends(service)): return s.list(u)
