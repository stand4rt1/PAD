import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://fastapi.tiangolo.com/tutorial/'


def parse_page(html):
    soup = BeautifulSoup(html, 'html.parser')
    article = soup.select_one('article.md-content__inner') or soup.select_one('main article')
    if article is None:
        raise ValueError('Documentation article not found')
    for item in article.select('nav, script, style, .headerlink, .md-content__button, .md-clipboard, .md-source-file, .linenos'):
        item.decompose()
    sections = []
    current = {'section': 'Introduction', 'text': ''}
    for node in article.select('h1,h2,h3,h4,p,li,pre,table'):
        if node.find_parent(['p', 'li', 'pre', 'table']):
            continue
        value = node.get_text(' ', strip=True)
        if not value:
            continue
        if node.name.startswith('h'):
            if current['text'].strip():
                sections.append(current)
            current = {'section': value, 'text': ''}
        else:
            current['text'] += value + '\n\n'
    if current['text'].strip():
        sections.append(current)
    if not sections:
        raise ValueError('No usable text found')
    return sections


def collect():
    dest = ROOT / 'data' / 'raw'
    dest.mkdir(parents=True, exist_ok=True)
    paths = json.loads((ROOT / 'configs' / 'sources.json').read_text())
    stats = dict(new=0, changed=0, unchanged=0, errors=0)
    for path in paths:
        url = BASE + path
        target = dest / (path.strip('/').replace('/', '__') + '.json')
        try:
            r = requests.get(url, timeout=45, headers={'User-Agent': 'PAD-University-Lab/1.0'})
            r.raise_for_status()
            sections = parse_page(r.text)
            digest = hashlib.sha256(json.dumps(sections, ensure_ascii=False).encode()).hexdigest()
            old = json.loads(target.read_text(encoding='utf-8')) if target.exists() else None
            if old and old['hash'] == digest:
                stats['unchanged'] += 1
                continue
            doc = dict(document_id=path, url=url, title=path.strip('/'), sections=sections,
                       hash=digest, updated_at=datetime.now(timezone.utc).isoformat())
            tmp = target.with_suffix('.tmp')
            tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding='utf-8')
            tmp.replace(target)
            stats['changed' if old else 'new'] += 1
        except (requests.RequestException, ValueError, OSError) as exc:
            stats['errors'] += 1
            logging.warning('%s: %s', url, exc)
    return stats


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    result = collect()
    print(json.dumps(result, indent=2))
    if result['errors']:
        raise SystemExit(1)
