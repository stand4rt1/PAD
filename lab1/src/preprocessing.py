import re
import json
from .grabber import ROOT


def normalize(text):
    return '\n\n'.join(re.sub(r'\s+', ' ', p).strip() for p in text.split('\n\n') if p.strip())


def split_text(text, strategy='overlap', size=160, overlap=40):
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError('Require size > overlap >= 0')
    if strategy in ('paragraph', 'section'):
        units = text.split('\n\n') if strategy == 'paragraph' else [text]
        return [' '.join(words[i:i+size]) for unit in units if (words := unit.split()) for i in range(0, len(words), size)]
    if strategy not in ('fixed', 'overlap'):
        raise ValueError('Unknown strategy')
    words = text.split()
    step = size - overlap if strategy == 'overlap' else size
    result = []
    for i in range(0, len(words), step):
        result.append(' '.join(words[i:i+size]))
        if i + size >= len(words):
            break
    return result


def load_chunks(strategy='overlap', size=160, overlap=40):
    chunks = []
    paths = sorted((ROOT / 'data' / 'raw').glob('*.json'))
    if not paths:
        raise RuntimeError('Run python -m src.grabber first')
    for path in paths:
        doc = json.loads(path.read_text(encoding='utf-8'))
        for s, section in enumerate(doc['sections']):
            for i, text in enumerate(split_text(normalize(section['text']), strategy, size, overlap)):
                if len(text.split()) >= 5:
                    chunks.append(dict(id=f"{doc['document_id']}:{s}:{i}", text=text, section=section['section'],
                                       **{k: doc[k] for k in ('url', 'title', 'document_id', 'updated_at')}))
    if not chunks:
        raise RuntimeError('No chunks')
    return chunks
