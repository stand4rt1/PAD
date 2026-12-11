"""Start seven independent services, use Ctrl+C to stop them all."""
import os,sys,time,subprocess,secrets,json,signal
from pathlib import Path
from urllib.request import urlopen
ROOT=Path(__file__).resolve().parent
RUNTIME=ROOT/'.runtime'; RUNTIME.mkdir(exist_ok=True)
secret_file=RUNTIME/'secrets.json'
if not secret_file.exists(): secret_file.write_text(json.dumps({'PAD_JWT_SECRET':secrets.token_hex(32),'PAD_INTERNAL_KEY':secrets.token_hex(32)}))
env={**os.environ,**json.loads(secret_file.read_text()),'PYTHONUNBUFFERED':'1'}
apps={'auth':8001,'user':8002,'documents':8004,'history':8005,'feedback':8006,'rag':8003,'gateway':8000}
def main():
    import socket
    for port in apps.values():
        with socket.socket() as s:
            if s.connect_ex(('127.0.0.1',port))==0: raise SystemExit(f'Port {port} already in use; stop previous server first.')
    processes=[]
    try:
        for name,port in apps.items():
            module='lab2.gateway.main' if name=='gateway' else 'lab2.services.'+name
            processes.append(subprocess.Popen([sys.executable,'-m','uvicorn',module+':app','--host','127.0.0.1','--port',str(port),'--no-access-log'],cwd=ROOT.parent,env=env))
        for _ in range(100):
            if any(p.poll() is not None for p in processes): raise SystemExit('A service exited. Check logs above.')
            try:
                for port in apps.values():
                    with urlopen(f'http://127.0.0.1:{port}/health',timeout=1): pass
                break
            except OSError: time.sleep(.25)
        else: raise SystemExit('Startup health check failed.')
        print('\nALL 7 PROCESSES ONLINE — http://127.0.0.1:8000 — Ctrl+C to stop\n',flush=True)
        while all(p.poll() is None for p in processes): time.sleep(.5)
        raise SystemExit('A service exited. Restart with python -m lab2.start.')
    except KeyboardInterrupt: pass
    finally:
        for p in processes:
            if p.poll() is None: p.terminate()
        for p in processes:
            try: p.wait(timeout=5)
            except subprocess.TimeoutExpired: p.kill(); p.wait()
if __name__=='__main__': main()
