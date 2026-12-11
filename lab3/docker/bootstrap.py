"""Start Document Service only after its configured corpus is available."""
import json
from lab2.services.documents import repo

expected = set(json.loads((repo.root / 'configs' / 'sources.json').read_text(encoding='utf-8')))

def complete():
    return expected <= {d['document_id'] for d in repo.corpus()['documents']}

if not complete():
    print('Initializing documentation:', repo.refresh(), flush=True)
if not complete():
    raise SystemExit('Incomplete corpus; check internet access and retry.')
print('Document corpus ready:', len(repo.corpus()['documents']), flush=True)
