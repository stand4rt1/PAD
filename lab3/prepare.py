"""Run from the project root using the existing lab1 environment."""
import json
import secrets
from pathlib import Path
from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
LAB1 = HERE.parent / 'lab1'


def write_env(path, values):
    for key, value in values.items():
        if any(ch in value for ch in '\r\n\x00'):
            raise ValueError(f'Invalid multiline value for {key}')
    path.write_text(''.join(f'{key}={value}\n' for key, value in values.items()), encoding='ascii')


def main():
    for file in [LAB1/'requirements.txt', HERE.parent/'lab2'/'requirements.txt', LAB1/'configs'/'sources.json']:
        if not file.is_file():
            raise SystemExit(f'Missing {file}; extract archive into project root.')
    path = HERE / '.secrets.env'
    if not path.exists():
        write_env(path, {key: secrets.token_hex(32) for key in ('PAD_JWT_SECRET', 'PAD_INTERNAL_KEY')})
    else:
        current = dotenv_values(path)
        if any(not current.get(key) or len(current[key]) < 32 for key in ('PAD_JWT_SECRET', 'PAD_INTERNAL_KEY')):
            raise SystemExit('Invalid .secrets.env; repair or regenerate before first deployment.')
    source = dotenv_values(LAB1 / '.env') if (LAB1 / '.env').exists() else {}
    lf = {key: source.get(key) or '' for key in ('LANGFUSE_PUBLIC_KEY', 'LANGFUSE_SECRET_KEY')}
    lf['LANGFUSE_BASE_URL'] = source.get('LANGFUSE_BASE_URL') or source.get('LANGFUSE_HOST') or 'https://cloud.langfuse.com'
    write_env(HERE / '.langfuse.env', lf)
    if not all(lf[k] for k in ('LANGFUSE_PUBLIC_KEY','LANGFUSE_SECRET_KEY')):
        print('Langfuse credentials not found; tracing disabled. RAG can still run.')
    else:
        print('Langfuse configuration copied privately.')
    expected = json.loads((LAB1/'configs'/'sources.json').read_text(encoding='utf-8'))
    seed = HERE/'docker'/'seed'
    seed.mkdir(parents=True, exist_ok=True)
    copied = 0
    for doc_id in expected:
        name = doc_id.strip('/').replace('/','__') + '.json'
        src = LAB1/'data'/'raw'/name
        if src.is_file():
            data = json.loads(src.read_text(encoding='utf-8'))
            if data.get('document_id') == doc_id and data.get('sections'):
                # Copy only the known public corpus schema; never arbitrary files.
                cleaned = {k:data[k] for k in ('document_id','url','title','sections','hash','updated_at')}
                (seed/name).write_text(json.dumps(cleaned, ensure_ascii=False),encoding='utf-8')
                copied += 1
    print(f'Public corpus prepared: {copied}/{len(expected)}. Missing documents will be fetched by Document Service.')
    print('LAB3 CONFIG READY (secrets not printed)')


if __name__ == '__main__':
    main()
