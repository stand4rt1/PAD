import os
from contextlib import contextmanager
from dotenv import load_dotenv
from .grabber import ROOT
from .generation import REFUSAL, generate, messages

load_dotenv(ROOT / '.env')

@contextmanager
def observation(name, kind='span', **kwargs):
    if not (os.getenv('LANGFUSE_PUBLIC_KEY') and os.getenv('LANGFUSE_SECRET_KEY')):
        yield None
        return
    from langfuse import get_client
    with get_client().start_as_current_observation(name=name, as_type=kind, **kwargs) as span:
        yield span


def flush():
    if os.getenv('LANGFUSE_PUBLIC_KEY') and os.getenv('LANGFUSE_SECRET_KEY'):
        from langfuse import get_client
        get_client().flush()


def answer(retriever, question, k=5, use_reranker=True, threshold=0.30, prompt='strict', model=None):
    model = model or os.getenv('OLLAMA_MODEL', 'qwen2.5:3b')
    with observation('rag-query', 'chain', input=question, metadata={'embedding': retriever.model, 'k': k, 'reranker': use_reranker, 'threshold': threshold, 'prompt': prompt}) as trace:
        with observation('retrieve-filter-rerank', 'retriever', input=question) as span:
            contexts = retriever.search(question, k, use_reranker, threshold)
            if span:
                span.update(output=contexts)
        if contexts:
            payload = messages(question, contexts, prompt)
            with observation('ollama-generation', 'generation', model=model, input=payload) as gen:
                text, usage = generate(payload, model)
                if gen:
                    gen.update(output=text, usage_details=usage)
        else:
            text = REFUSAL
        result = {'answer': text, 'sources': [{**c, 'citation': i} for i,c in enumerate(contexts, 1)]}
        if trace:
            trace.update(output=result)
        return result
