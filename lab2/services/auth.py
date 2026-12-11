import hashlib, hmac, secrets, sqlite3, time, uuid
import jwt
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from lab2.common import Repository, app_for, db_ready, setting

app=app_for('auth')
repo=Repository('auth','CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY,email TEXT UNIQUE NOT NULL,password TEXT NOT NULL)')
db_ready(app,repo)
from lab2.schemas import Credentials
def hash_password(password,salt=None):
    salt=salt or secrets.token_hex(16)
    return salt+':'+hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),600000).hex()

class AuthService:
    def __init__(self,repository): self.repo=repository
    def register(self,body):
        try: self.repo.write('INSERT INTO accounts VALUES(?,?,?)',(uuid.uuid4().hex,body.email,hash_password(body.password)))
        except sqlite3.IntegrityError: raise HTTPException(409,'Email already registered')
        return self.login(body)
    def login(self,body):
        account=self.repo.one('SELECT * FROM accounts WHERE email=?',(body.email,))
        if not account or not hmac.compare_digest(account['password'],hash_password(body.password,account['password'].split(':')[0])): raise HTTPException(401,'Invalid credentials')
        now=int(time.time())
        return {'access_token':jwt.encode({'sub':account['id'],'email':account['email'],'iss':'pad-auth','iat':now,'exp':now+3600*8},setting('PAD_JWT_SECRET'),algorithm='HS256'),'token_type':'bearer'}
def service(): return AuthService(repo)
@app.post('/register',status_code=201)
def register(body:Credentials,s:AuthService=Depends(service)): return s.register(body)
@app.post('/login')
def login(body:Credentials,s:AuthService=Depends(service)): return s.login(body)
