"""Static cross-check of deployment files. Requires PyYAML (also used by lab1 dependencies)."""
from pathlib import Path
import json
import yaml

HERE=Path(__file__).resolve().parent
PORTS={'auth':8001,'user':8002,'rag':8003,'documents':8004,'history':8005,'feedback':8006,'gateway':8000}

def main():
    compose=yaml.safe_load((HERE/'compose.yaml').read_text())
    k=HERE/'k8s'
    config=yaml.safe_load((k/'configmap.yaml').read_text())['data']
    resources=yaml.safe_load((k/'kustomization.yaml').read_text())['resources']
    assert set(compose['services'])==set(PORTS)
    assert all((k/r).is_file() for r in resources)
    assert len(resources)==22
    for name,port in PORTS.items():
        item=compose['services'][name]
        d=yaml.safe_load((k/'deployments'/f'{name}.yaml').read_text())['spec']
        s=yaml.safe_load((k/'services'/f'{name}.yaml').read_text())['spec']
        c=d['template']['spec']['containers'][0]
        df=HERE/'docker'/f'{name}.Dockerfile'
        assert df.is_file() and df.with_name(df.name+'.dockerignore').is_file()
        cmd=json.loads(df.read_text().split('CMD ')[-1].strip())
        assert str(port) in ' '.join(cmd) and '0.0.0.0' in ' '.join(cmd)
        assert item['image']==c['image']==f'pad-{name}:lab3'
        assert c['imagePullPolicy']=='Never' and c['ports'][0]['containerPort']==port
        assert s['selector']==d['selector']['matchLabels']==d['template']['metadata']['labels']
        assert s['ports'][0]['port']==port and s['ports'][0]['targetPort']=='http'
        assert c['livenessProbe']['httpGet']['path']=='/health'
        assert c['readinessProbe']['httpGet']['path']=='/ready'
        assert c['resources']['requests'] and c['resources']['limits']
        assert c['securityContext']['runAsNonRoot']
        assert item['healthcheck']['test'] and item['mem_limit']
        assert {x['secretRef']['name'] for x in c['envFrom'] if 'secretRef' in x} == ({'pad-secrets','pad-langfuse'} if name=='rag' else {'pad-secrets'})
        if name!='gateway':
            assert config[f'PAD_{name.upper()}_URL']==f'http://{name}:{port}'
            assert 'ports' not in item and d['strategy']['type']=='Recreate'
            assert (k/'pvc'/f'{name}.yaml').exists() and item['volumes']
        else:
            assert item['ports']==['127.0.0.1:8000:8000'] and d['strategy']['type']=='RollingUpdate'
        print(f'{name}: Dockerfile / Compose / Deployment / Service OK')
    print('STATIC CHECK PASSED (7 services, 6 PVCs, 22 Kustomize resources)')

if __name__=='__main__': main()
