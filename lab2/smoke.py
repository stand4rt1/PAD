"""Real local end-to-end test; creates a disposable test account and a rating."""
import uuid,httpx

def main():
    with httpx.Client(base_url='http://127.0.0.1:8000',timeout=380) as c:
        def call(method,path,**kw):
            r=c.request(method,path,**kw); r.raise_for_status(); print(method,path,r.status_code,flush=True); return r.json()
        status=call('GET','/api/status'); assert len(status)==6 and set(status.values())=={'online'},status
        email='smoke-'+uuid.uuid4().hex[:10]+'@example.com'; body={'email':email,'password':uuid.uuid4().hex}
        token=call('POST','/api/auth/register',json=body)['access_token']; c.headers['Authorization']='Bearer '+token
        assert call('GET','/api/users/me')['email']==email
        assert call('PUT','/api/users/me',json={'display_name':'Smoke test'})['display_name']=='Smoke test'
        docs=call('GET','/api/documents'); assert docs,'No corpus'
        result=call('POST','/api/rag/ask',json={'question':'How can a query parameter be optional?'})
        assert result['answer'] and result['sources'] and result['history_saved'],result
        assert any(x['id']==result['history_id'] for x in call('GET','/api/history'))
        assert call('POST','/api/feedback',json={'entry_id':result['history_id'],'rating':5,'comment':'Automated smoke test (not human quality rating)'})['rating']==5
        assert any(x['entry_id']==result['history_id'] for x in call('GET','/api/feedback'))
        print('END-TO-END PASSED: six business services, gateway, generation, history, feedback')
if __name__=='__main__': main()
