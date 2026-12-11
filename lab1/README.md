# PAD — Lab 1: FastAPI Docs Assistant

RAG по англоязычной официальной документации FastAPI. Вопросы и ответы экспериментов — на английском (выбраны компактные англоязычные embedding-модели). Это стартовая реализация; численные результаты не заполнены до реального запуска.

## Архитектура
HTTP grabber → HTML parser → hash/dedup → preprocessing → chunking → embeddings → FAISS → retrieval → threshold/dedup → optional CrossEncoder → Ollama → answer + source URLs. Langfuse регистрирует цепочку запросов, контекст, генерацию и метрики генерационных экспериментов. Без ключей трассировка отключена; для сдачи включить её обязательно.

## Технологии
Python 3.11, BeautifulSoup, Requests, Sentence Transformers (all-MiniLM-L6-v2 и BAAI/bge-small-en-v1.5, обе 384 измерения; CPU, английский), FAISS IndexFlatIP с нормализованными векторами (cosine similarity), CrossEncoder ms-marco-MiniLM-L-6-v2, Ollama Qwen2.5 3B, Langfuse Cloud. Выбор: небольшой размер моделей, локальная генерация, без платных API. Индексы кэшируются с учётом конфигурации и содержимого корпуса.

## Запуск (PowerShell, из lab1)
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```
Установить Ollama с https://ollama.com/download, убедиться, что оно запущено, выполнить `ollama pull qwen2.5:3b`. Создать проект на https://cloud.langfuse.com и вписать два ключа из настроек проекта в `.env`. Не коммитить `.env`.
Если мало места на C:, до скачивания моделей задать `$env:HF_HOME='D:\dev\cache\huggingface'` в PowerShell; для Ollama задать постоянную пользовательскую переменную `OLLAMA_MODELS` на D: и перезапустить Ollama до `pull`.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m src.grabber
.\.venv\Scripts\python.exe -m src.grabber
.\.venv\Scripts\python.exe -m src.cli "How can a query parameter be optional?"
.\.venv\Scripts\python.exe -m src.evaluation --limit 3 --configs baseline reranker
.\.venv\Scripts\python.exe -m src.evaluation --generate
```
Первый запуск скачивает модели. Повторный grabber должен показать unchanged для неизменённых страниц. CLI выводит JSON; HTTP API будет добавлен в lab2. Если Ollama недоступна, проверить `ollama list` и локальный сервер. В Langfuse проверить наличие rag-query с дочерними observations. Для отчёта сохранить скриншот реального trace.

## Эксперименты
30 предварительно составленных вопросов, в том числе 4 вне базы и 4 по нескольким документам. Файл `data/questions.json` содержит эталонные ответы и релевантные страницы; перед сдачей сверить с фактически скачанным корпусом. `--limit` предназначен только для smoke test. Полный запуск сравнивает 13 конфигураций retrieval: размер/стратегия chunk, overlap, embeddings, K, reranker, threshold. `--generate` дополнительно сравнивает два prompts на конфигурации с лучшими MRR и Recall. Сравнение конфигураций — относительно общей baseline, не полный факторный эксперимент. Размер chunk считается в словах; модели имеют собственный tokenizer и могут обрезать длинные последовательности. Режим section сохраняет границы заголовков и ограничивает размер длинных секций.

Recall — доля найденных эталонных страниц; Precision — доля релевантных chunks среди возвращённых, MRR — обратный ранг первого релевантного chunk, Hit Rate — наличие релевантного chunk. Разметка по страницам, а не точным chunks; это приближённая оценка. Для вопросов без ответа отдельно измеряется доля пустых контекстов. Для генерации: keyword coverage (приближение, не доказательство фактической точности), правильный отказ, ошибочный отказ, наличие корректно пронумерованных ссылок (не доказательство соответствия цитаты ответу), latency. Для полноценного анализа дополнительно вручную оценить фактическую правильность и подтверждённость ответа по `generation_details.json`.

Файлы результатов появятся в `experiments/`: retrieval_summary.csv, retrieval_details.json, generation_summary.csv, generation_details.json. Выводы формулируются по измерениям, не заранее. Для следующей лабораторной вынести RAG в самостоятельный сервис и добавить другие бизнес-сервисы.

## Источники
- https://github.com/Randwow/PAD
- https://fastapi.tiangolo.com/tutorial/
- https://langfuse.com/docs/observability/sdk/instrumentation
- https://docs.ollama.com/api/chat
