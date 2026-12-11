# PAD — Lab 2: FastAPI Docs Assistant

Продолжение lab1. Шесть независимых бизнес-сервисов и API Gateway с веб-интерфейсом. Каждый сервис имеет свой REST API, Swagger, конфигурацию, логи и `/health`, `/ready`.

## Запуск на Windows

Распаковать архив так, чтобы `lab2` была рядом с `lab1`. Запускать из корня репозитория. Python 3.11, Ollama, данные и зависимости lab1 должны быть установлены. Если корпус отсутствует, сначала выполнить `python -m src.grabber` из `lab1` в его виртуальном окружении.

```powershell
cd D:\dev\projects\pad-fastapi
.\lab1\.venv\Scripts\python.exe -m pip install -r lab2\requirements.txt
.\lab1\.venv\Scripts\python.exe -m unittest discover -s lab2/tests -v
.\lab1\.venv\Scripts\python.exe -m lab2.start
```

Открыть http://127.0.0.1:8000. Зарегистрироваться с тестовым email (реальная почта не требуется) и отдельным тестовым паролем. Задать вопрос на английском, проверить источники, историю, оценить ответ. Ctrl+C останавливает процессы. Повторный запуск сохраняет данные и секреты в `lab2/.runtime` (исключено из Git).

## Архитектура

| Сервис | Порт | Хранилище | Ответственность |
|---|---:|---|---|
| Auth | 8001 | auth.sqlite3 | Регистрация и JWT, PBKDF2-HMAC-SHA256 с солью |
| User | 8002 | user.sqlite3 | Профиль, изменение имени |
| RAG | 8003 | собственный FAISS и копия корпуса | Retrieval и генерация с использованием lab1 |
| Documents | 8004 | собственный JSON-корпус | Получение, обновление и выдача документации |
| History | 8005 | history.sqlite3 | Хранение вопросов, ответов и источников |
| Feedback | 8006 | feedback.sqlite3 | Оценки ответов пользователя |
| Gateway + UI | 8000 | нет | Маршрутизация, web UI, проверка JWT |

```mermaid
flowchart LR
 UI[Browser] --> G[Gateway]
 G --> A[Auth]
 G --> U[User]
 G --> R[RAG]
 G --> D[Documents]
 G --> H[History]
 G --> F[Feedback]
 R -->|GET corpus| D
 R -->|POST entry| H
 F -->|GET entry / ownership| H
 R --> O[Ollama]
 R --> L[Langfuse]
 A --> ADB[(Auth SQLite)]
 U --> UDB[(User SQLite)]
 H --> HDB[(History SQLite)]
 F --> FDB[(Feedback SQLite)]
 D --> DD[(JSON corpus)]
 R --> RD[(FAISS)]
```

Сервисы запускаются отдельными процессами и взаимодействуют по HTTP. Они не обращаются к чужим БД. Documents при первом запуске копирует результаты grabber из lab1, далее хранит их независимо. RAG получает корпус через закрытый REST endpoint и обновляет локальный FAISS при изменении ревизии. Из lab1 используются исходные модули и конфигурация Langfuse/Ollama; код lab1 не изменяется. BGE + strict prompt выбраны по результатам lab1 (лучший MRR BGE; strict повышает долю корректных ссылок). Reranker отключён для данной конфигурации по результатам сравнения.

## Паттерны

- MVC: модель — Pydantic и предметные данные; controller — обработчики FastAPI в `gateway/main.py`; view — Jinja2 HTML/JS `gateway/templates/index.html`.
- Repository: `common.Repository`, `DocumentRepository`, `RagRepository` изолируют доступ к хранилищам.
- Service Layer: AuthService, UserService, HistoryService, FeedbackService, DocumentService, RagService реализуют бизнес-логику.
- DI: `Depends(service)` внедряет слой сервиса, `Depends(identity)` проверяет JWT. Репозитории передаются конструкторам сервисов. В тестах внешние вызовы заменяются mock.

## API

Gateway Swagger: http://127.0.0.1:8000/docs. Каждый сервис также имеет `/docs` и `/openapi.json` на своём порту.

| Method | Gateway path | Назначение |
|---|---|---|
| POST | /api/auth/register | email, password → JWT |
| POST | /api/auth/login | JWT |
| GET/PUT | /api/users/me | профиль |
| POST | /api/rag/ask | question → answer, sources, history_id |
| GET | /api/documents | список документов |
| POST | /api/documents/refresh | повторный grabber |
| GET | /api/history | история пользователя |
| GET | /api/history/{id} | запись истории |
| POST/GET | /api/feedback | entry_id, rating 1–5, comment / список |
| GET | /api/status | состояние процессов |

После регистрации все бизнес-запросы требуют `Authorization: Bearer <token>`. Запись в историю и выдача полного корпуса защищены дополнительным внутренним ключом. Feedback проверяет принадлежность записи через History. Некорректные данные → 422; нет JWT → 401; чужая запись → 404; повторная регистрация → 409; недоступный сервис → 503; timeout → 504. При недоступной History RAG может вернуть ответ с `history_saved:false`.

## Configuration / logging

`PAD_JWT_SECRET`, `PAD_INTERNAL_KEY` создаются в локальном `.runtime/secrets.json` при первом запуске. Для отдельного запуска uvicorn задать эти переменные вручную (одинаковые у сервисов); адреса задаются `PAD_AUTH_URL`, `PAD_USER_URL`, `PAD_RAG_URL`, `PAD_DOCUMENTS_URL`, `PAD_HISTORY_URL`, `PAD_FEEDBACK_URL`, хранилище — `PAD_RUNTIME`. `lab1/.env` продолжает использоваться для Langfuse и Ollama. Никогда не публиковать `.env` или `.runtime`.

Логи в JSON содержат timestamp, service, level, request_id, message; request_id передаётся между сервисами. Не логируются пароли и токены. `/health` показывает доступность процесса; `/ready` проверяет локальное хранилище или необходимые зависимости (RAG — Documents и доступность API Ollama). Локальный учебный режим: HTTP loopback, общий ключ подписи JWT, SQLite (один экземпляр каждого stateful сервиса); обновление документации доступно авторизованным пользователям. Для production потребуются TLS, управление ролями/лимитами, внешняя БД/хранилище и менеджер секретов.

## Тестирование

9 автоматических тестов: регистрация/вход, ограничения доступа, профиль, изоляция истории, оценивание, RAG orchestration (mock), отказ History (mock), внутренний endpoint, Gateway и health. Дополнительно проверен старт семи отдельных процессов и реальные запросы Gateway → Auth/User/History/Feedback/Documents. Реальную генерацию и запись Langfuse необходимо проверить на компьютере с моделями и корпусом lab1. `python -m lab2.smoke` выполняет реальный end-to-end тест в уже запущенной системе.

Для отчёта: сделать скриншоты UI с ответом и источниками, истории и рейтинга, Swagger, терминала с тестами/логами, трассировки Langfuse. Результаты предыдущей лабораторной находятся в `lab1/experiments`; новые результаты — по smoke test.

Асинхронный брокер не реализован: взаимодействие REST достаточно по обязательным требованиям, асинхронный сценарий указан в методичке как желательный. Docker Compose, Dockerfile и Kubernetes — следующий этап lab3, не требуются для локального запуска.
