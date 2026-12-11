import argparse
import json
import os
from .rag import answer, flush
from .retrieval import Retriever


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('question', nargs='?')
    args = parser.parse_args()
    if not (os.getenv('LANGFUSE_PUBLIC_KEY') and os.getenv('LANGFUSE_SECRET_KEY')):
        print('WARNING: Langfuse is disabled. Configure .env before submission.')
    retriever = Retriever()
    try:
        while True:
            question = args.question or input('Question (exit to quit): ').strip()
            if question.lower() == 'exit':
                break
            if question:
                print(json.dumps(answer(retriever, question), ensure_ascii=False, indent=2))
            if args.question:
                break
    finally:
        flush()

if __name__ == '__main__':
    main()
