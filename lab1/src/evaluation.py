import argparse
import csv
import json
import re
import time
from pathlib import Path
from .grabber import ROOT
from .retrieval import Retriever, DEFAULT_MODEL, ALT_MODEL
from .rag import answer, flush, observation
from .generation import REFUSAL

BASE = dict(model=DEFAULT_MODEL, strategy='overlap', size=160, overlap=40, k=5, use_reranker=False, threshold=0.30)
CONFIGS = {
    'baseline': {}, 'fixed': {'strategy':'fixed'}, 'paragraph': {'strategy':'paragraph'},
    'section': {'strategy':'section','size':220}, 'small_chunks': {'size':80,'overlap':20},
    'overlap_0': {'overlap':0}, 'overlap_60': {'overlap':60}, 'bge': {'model':ALT_MODEL},
    'top3': {'k':3}, 'top10': {'k':10}, 'top20': {'k':20}, 'reranker': {'use_reranker':True},
    'threshold_045': {'threshold':0.45},
}


def retrieval_metrics(results, expected):
    expected = set(expected)
    found = {c['document_id'] for c in results}
    if not expected:
        return {'no_context': int(not results)}
    hits = [c['document_id'] in expected for c in results]
    return {'recall': len(found & expected)/len(expected), 'precision': sum(hits)/len(hits) if hits else 0,
            'mrr': next((1/i for i,v in enumerate(hits,1) if v),0), 'hit_rate': int(any(hits))}


def aggregate(rows):
    keys = sorted({k for r in rows for k in r})
    return {k: round(sum(vals)/len(vals),4) for k in keys if (vals := [r[k] for r in rows if k in r and isinstance(r[k], (int,float))])}


def write(name, details, summaries):
    out = ROOT/'experiments'
    out.mkdir(exist_ok=True)
    (out/f'{name}_details.json').write_text(json.dumps(details,ensure_ascii=False,indent=2),encoding='utf-8')
    fields = sorted({k for row in summaries for k in row})
    with (out/f'{name}_summary.csv').open('w',newline='',encoding='utf-8') as f:
        writer = csv.DictWriter(f,fieldnames=fields); writer.writeheader(); writer.writerows(summaries)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--generate', action='store_true', help='Also run 30 questions with two prompt variants')
    p.add_argument('--limit', type=int, default=0, help='Quick smoke test only; omit for full evaluation')
    p.add_argument('--configs', nargs='+', choices=list(CONFIGS), default=list(CONFIGS))
    args=p.parse_args()
    questions=json.loads((ROOT/'data/questions.json').read_text())
    if args.limit: questions=questions[:args.limit]
    details=[]; summary=[]; indexes={}
    def get_index(config):
        options={k:config[k] for k in ('model','strategy','size','overlap')}
        key=tuple(options.values())
        if key not in indexes:
            # Keep at most two live indexes/encoders; disk caches remain available.
            if len(indexes)>=2: indexes.pop(next(iter(indexes)))
            indexes[key]=Retriever(**options)
        return indexes[key]
    for name in args.configs:
        config={**BASE,**CONFIGS[name]}; retriever=get_index(config); metrics=[]
        for item in questions:
            start=time.perf_counter()
            results=retriever.search(item['question'],config['k'],config['use_reranker'],config['threshold'])
            scores=retrieval_metrics(results,item['relevant_docs']); scores['latency_s']=time.perf_counter()-start
            metrics.append(scores)
            details.append(dict(config=name,question=item,results=results,metrics=scores))
        row={'config':name,'embedding_dimension':retriever.dimension,'questions':len(questions),**aggregate(metrics)}
        summary.append(row); print(row,flush=True)
        write('retrieval',details,summary)
    if args.generate:
        # Select best retrieval configuration by measured MRR, then recall.
        winner=max(summary,key=lambda r:(r.get('mrr',0),r.get('recall',0)))['config']
        cfg={**BASE,**CONFIGS[winner]}; retriever=get_index(cfg); details=[]; summary=[]
        try:
            for prompt in ('baseline','strict'):
                metrics=[]
                for item in questions:
                    start=time.perf_counter()
                    with observation('evaluation-case', 'span', input=item, metadata={'prompt':prompt,'config':winner}) as span:
                        result=answer(retriever,item['question'],cfg['k'],cfg['use_reranker'],cfg['threshold'],prompt)
                        text=result['answer'].lower(); refused=REFUSAL.lower() in text
                        scores={'latency_s':time.perf_counter()-start}
                        if item['kind']=='unanswerable': scores['correct_refusal']=int(refused)
                        else:
                            scores['keyword_coverage']=sum(x.lower() in text for x in item['keywords'])/len(item['keywords'])
                            scores['false_refusal']=int(refused)
                            citations=[int(x) for x in re.findall(r'\[(\d+)\]',text)]
                            scores['valid_citation']=int(bool(citations) and all(1<=x<=len(result['sources']) for x in citations))
                        if span: span.update(output={'result':result,'metrics':scores})
                    metrics.append(scores); details.append(dict(prompt=prompt,config=winner,question=item,result=result,metrics=scores))
                    write('generation',details,summary+[{'prompt':prompt,'config':winner,'questions':len(metrics),**aggregate(metrics)}])
                summary.append({'prompt':prompt,'config':winner,'questions':len(metrics),**aggregate(metrics)})
                print(summary[-1],flush=True)
        finally: flush()

if __name__=='__main__': main()
