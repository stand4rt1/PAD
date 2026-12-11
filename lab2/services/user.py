from fastapi import Depends
from pydantic import BaseModel, Field
from lab2.common import Repository, app_for, db_ready, identity
app=app_for('user')
repo=Repository('user','CREATE TABLE IF NOT EXISTS profiles(id TEXT PRIMARY KEY,email TEXT NOT NULL,display_name TEXT NOT NULL)')
db_ready(app,repo)
from lab2.schemas import Profile
class UserService:
    def __init__(self,repository): self.repo=repository
    def get(self,u):
        self.repo.write('INSERT OR IGNORE INTO profiles VALUES(?,?,?)',(u['sub'],u['email'],u['email'].split('@')[0]))
        return self.repo.one('SELECT * FROM profiles WHERE id=?',(u['sub'],))
    def update(self,u,body):
        self.get(u); self.repo.write('UPDATE profiles SET display_name=? WHERE id=?',(body.display_name,u['sub'])); return self.get(u)
def service(): return UserService(repo)
@app.get('/me')
def me(u=Depends(identity),s:UserService=Depends(service)): return s.get(u)
@app.put('/me')
def update(body:Profile,u=Depends(identity),s:UserService=Depends(service)): return s.update(u,body)
