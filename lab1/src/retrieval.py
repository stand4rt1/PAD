import hashlib
import json
from functools import lru_cache
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer, CrossEncoder
from .grabber import ROOT
from .preprocessing import load_chunks

DEFAULT_MODEL = 'sentence-transformers/all-MiniLM-L6-v2'
ALT_MODEL = 'BAAI/bge-small-en-v1.5'

@lru_cache(maxsize=2)
def embedder(name):
    return SentenceTransformer(name, device='cpu')

@lru_cache(maxsize=1)
def reranker():
    return CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2', device='cpu')

class Retriever:
    def __init__(self, model=DEFAULT_MODEL, strategy='overlap', size=160, overlap=40):
        self.model = model
        self.chunks = load_chunks(strategy, size, overlap)
        self.encoder = embedder(model)
        key = hashlib.sha256(json.dumps([model, strategy, size, overlap, self.chunks], sort_keys=True).encode()).hexdigest()[:24]
        directory = ROOT / 'data' / 'indexes'
        directory.mkdir(exist_ok=True, parents=True)
        path = directory / f'{key}.faiss'
        if path.exists():
            self.index = faiss.read_index(str(path))
        else:
            texts = [c['section'] + '\n' + c['text'] for c in self.chunks]
            vectors = np.asarray(self.encoder.encode(texts, normalize_embeddings=True, show_progress_bar=True), dtype='float32')
            self.index = faiss.IndexFlatIP(vectors.shape[1])
            self.index.add(vectors)
            faiss.write_index(self.index, str(path))
        self.dimension = self.index.d

    def search(self, question, k=5, use_reranker=True, threshold=0.30):
        if k < 1:
            raise ValueError('k must be positive')
        q = 'Represent this sentence for searching relevant passages: ' + question if self.model == ALT_MODEL else question
        vector = np.asarray(self.encoder.encode([q], normalize_embeddings=True), dtype='float32')
        count = min(len(self.chunks), max(20, k) if use_reranker else k)
        scores, ids = self.index.search(vector, count)
        results, seen = [], set()
        for score, idx in zip(scores[0], ids[0]):
            if idx < 0 or float(score) < threshold:
                continue
            chunk = self.chunks[int(idx)]
            if chunk['text'] in seen:
                continue
            seen.add(chunk['text'])
            results.append({**chunk, 'similarity': float(score)})
        if use_reranker and results:
            ranks = reranker().predict([(question, c['section']+' '+c['text']) for c in results])
            for c, score in zip(results, ranks):
                c['rerank_score'] = float(score)
            results.sort(key=lambda c: c['rerank_score'], reverse=True)
        return results[:k]
