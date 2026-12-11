import os,tempfile,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
TMP=tempfile.TemporaryDirectory()
os.environ.update(PAD_RUNTIME=TMP.name,PAD_JWT_SECRET='test-secret-not-for-production-123456789',PAD_INTERNAL_KEY='test-internal')
from lab2.services import auth,user,history,feedback,rag,documents
from lab2.gateway import main as gateway
class ServicesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.auth=TestClient(auth.app); cls.user=TestClient(user.app); cls.history=TestClient(history.app); cls.feedback=TestClient(feedback.app); cls.rag=TestClient(rag.app); cls.docs=TestClient(documents.app); cls.gateway=TestClient(gateway.app)
        def register(email):
            r=cls.auth.post('/register',json={'email':email,'password':'StrongPass123'}); assert r.status_code==201,r.text; return {'Authorization':'Bearer '+r.json()['access_token']}
        cls.a=register('a@example.com'); cls.b=register('b@example.com'); cls.internal={**cls.a,'x-internal-key':'test-internal'}
    def test_health(self):
        for c in [self.auth,self.user,self.history,self.feedback,self.rag,self.docs,self.gateway]: self.assertEqual(c.get('/health').status_code,200)
    def test_login(self):
        self.assertEqual(self.auth.post('/login',json={'email':'a@example.com','password':'wrongpass'}).status_code,401)
        self.assertEqual(self.auth.post('/login',json={'email':'a@example.com','password':'StrongPass123'}).status_code,200)
        self.assertEqual(self.auth.post('/register',json={'email':'a@example.com','password':'StrongPass123'}).status_code,409)
    def test_profile(self):
        self.assertEqual(self.user.get('/me').status_code,401)
        self.assertEqual(self.user.put('/me',headers=self.a,json={'display_name':'Ilie'}).json()['display_name'],'Ilie')
        self.assertNotEqual(self.user.get('/me',headers=self.b).json()['display_name'],'Ilie')
    def add(self):
        r=self.history.post('/entries',headers=self.internal,json={'question':'test','answer':'answer','sources':[]}); self.assertEqual(r.status_code,201,r.text); return r.json()['id']
    def test_history(self):
        id=self.add(); self.assertEqual(self.history.get('/entries/'+id,headers=self.b).status_code,404)
        self.assertEqual(self.history.post('/entries',headers=self.a,json={'question':'x','answer':'y','sources':[]}).status_code,403)
    def test_feedback(self):
        id=self.add()
        def fake_call(service,method,path,**kw):
            r=self.history.get(path,headers={'Authorization':'Bearer '+kw['token']});
            if r.status_code!=200:
                from fastapi import HTTPException
                raise HTTPException(r.status_code,'Not found')
            return r.json()
        with patch('lab2.services.feedback.call',side_effect=fake_call):
            self.assertEqual(self.feedback.post('/ratings',headers=self.a,json={'entry_id':id,'rating':5}).status_code,200)
            self.assertEqual(self.feedback.post('/ratings',headers=self.b,json={'entry_id':id,'rating':5}).status_code,404)
            self.assertEqual(self.feedback.post('/ratings',headers=self.a,json={'entry_id':id,'rating':6}).status_code,422)
    def test_rag_orchestration(self):
        with patch.object(rag.repo,'query',return_value={'answer':'mocked model response','sources':[]}),patch('lab2.services.rag.call',return_value={'id':'abc'}) as remote:
            r=self.rag.post('/ask',headers=self.a,json={'question':'What is FastAPI?'})
            self.assertTrue(r.json()['history_saved']); self.assertEqual(remote.call_args.args[:3],('history','POST','/entries'))
    def test_rag_history_failure(self):
        from fastapi import HTTPException
        with patch.object(rag.repo,'query',return_value={'answer':'mocked model response','sources':[]}),patch('lab2.services.rag.call',side_effect=HTTPException(503,'offline')):
            r=self.rag.post('/ask',headers=self.a,json={'question':'test'}); self.assertEqual(r.status_code,200); self.assertFalse(r.json()['history_saved'])
    def test_documents_internal(self):
        self.assertEqual(self.docs.get('/internal/corpus').status_code,403)
        self.assertIn('revision',self.docs.get('/internal/corpus',headers=self.internal).json())
    def test_gateway_view(self):
        self.assertIn('FastAPI Docs Assistant',self.gateway.get('/').text)
        self.assertEqual(self.gateway.get('/api/history').status_code,401)
        with patch('lab2.gateway.main.call',return_value=[]) as remote:
            self.assertEqual(self.gateway.get('/api/history',headers=self.a).status_code,200); self.assertEqual(remote.call_args.args[:3],('history','GET','/entries'))
if __name__=='__main__': unittest.main()
