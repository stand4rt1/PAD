# PAD Lab 3 — Docker and Kubernetes

## 1. Назначение
Контейнеризация FastAPI Docs Assistant из lab2. Исходники lab1/lab2 не заменяются. Семь Docker images, семь Deployment и Service. В качестве кластера используется Docker Desktop Kubernetes (kubeadm, один узел). Minikube не требуется. Ollama остаётся на Windows, модель Qwen2.5:3b используется через HTTP. Это внешняя зависимость RAG, а не восьмой бизнес-сервис.

## 2. Архитектура
```text
Browser / smoke test -> gateway:8000 -> auth:8001, user:8002,
                                        rag:8003, documents:8004,
                                        history:8005, feedback:8006
rag -> documents (corpus), history (save answer), Ollama (Windows)
feedback -> history (ownership check)
auth/user/history/feedback -> independent SQLite PVCs
rag/documents -> independent persistent data PVCs
```
Docker Compose и Kubernetes используют DNS-имена сервисов, а не localhost. Только gateway публикует порт на Windows (localhost:8000, или port-forward). Stateful сервисы имеют одну реплику и Recreate strategy; gateway — stateless, RollingUpdate и может масштабироваться. SQLite не предназначена для горизонтального масштабирования между узлами; при переходе на несколько узлов нужна подходящая БД. В Kubernetes PVC используют локальный StorageClass Docker Desktop. Тома Compose и Kubernetes независимы (новые аккаунты, история и оценки в каждом окружении).

## 3. Технологии
Python 3.11 slim, FastAPI, Uvicorn, HTTPX, SQLite, JWT, FAISS, Sentence Transformers (BGE), PyTorch CPU, Ollama, Langfuse, Docker Compose v2, Kubernetes. Dockerfiles переиспользуют базовые слои, не включают виртуальное окружение и ключи, приложения запускаются от UID 10001. RAG скачивает BGE в образ один раз, не скачивает Qwen. Для PVC используется короткий root init container для выставления владельца тома. Документы при подготовке копируются из lab1; при отсутствии автоматически загружаются из официальной документации.

## 4. Установка
Windows PowerShell, Docker Desktop Linux containers + WSL 2. Установить программу и данные на D: (раздельные директории). Официальная инструкция: https://docs.docker.com/desktop/setup/install/windows-install/ . Желательно иметь запас места на D: и минимум 8 ГБ RAM системы (16 ГБ комфортнее). После запуска Docker проверить `docker version`, `docker compose version`, `docker info`. Включать Kubernetes после тестирования Compose. Не запускать lab2.start одновременно: порт 8000 будет занят.

Из корня проекта:
```powershell
.\lab1\.venv\Scripts\python.exe lab3\prepare.py
```
Скрипт создаёт игнорируемые `.secrets.env`, `.langfuse.env`, копирует только публичный корпус в `docker/seed`. Langfuse credentials берутся из lab1/.env; при отсутствии tracing выключен. Ключи не печатаются. Для нового запуска сохраняется ранее созданный JWT secret. Не публикуйте эти env-файлы.

Проверить Ollama:
```powershell
ollama list
Invoke-RestMethod http://127.0.0.1:11434/api/tags
```
Проверить доступ к Ollama из контейнера (Docker должен быть запущен):
```powershell
docker run --rm python:3.11-slim python -c "import urllib.request; print(urllib.request.urlopen('http://host.docker.internal:11434/api/tags', timeout=10).read().decode())"
```
Если проверка не проходит, сначала проверить, запущен ли Ollama и доступен ли через Docker Desktop. Не открывайте Ollama в публичную сеть: он не имеет встроенной авторизации для локального API. Если необходима настройка адреса прослушивания, делайте это только с ограничением доступа через firewall; не отключайте firewall. Конфигурация допускает другой доступный из Docker адрес: `$env:PAD_OLLAMA_URL='http://...:11434'` для Compose и изменение `data.OLLAMA_URL` ConfigMap для Kubernetes. Не заменять на localhost внутри контейнера.

## 5. Docker Compose
Из корня проекта:
```powershell
docker compose -f lab3/compose.yaml config --quiet
docker compose -f lab3/compose.yaml build
docker compose -f lab3/compose.yaml up -d
docker compose -f lab3/compose.yaml ps
docker compose -f lab3/compose.yaml logs --tail 30
```
Первый build скачивает Python dependencies, CPU Torch и BGE. `ps` должен показать семь healthy контейнеров. Если зависимость не готова, проверить `docker compose -f lab3/compose.yaml logs rag documents`. Проверить UI http://127.0.0.1:8000 и Swagger http://127.0.0.1:8000/docs.
```powershell
.\lab1\.venv\Scripts\python.exe -m lab2.smoke
```
Ожидается END-TO-END PASSED; вывод не считается результатом до реального запуска. Сделать скриншоты `ps`, UI с ответом, smoke. Остановить Compose (тома сохранятся):
```powershell
docker compose -f lab3/compose.yaml down
```
Не добавлять `-v`, если нужно сохранить данные.

## 6. Kubernetes
В Docker Desktop Settings -> Kubernetes (или Kubernetes view) создать локальный кластер, выбрать **kubeadm**. Дождаться Running, открыть новый терминал. Кластер использует собранные локально images `pad-*:lab3` (imagePullPolicy: Never). Не переключать image store после сборки. Если ErrImageNeverPull, проверить контекст Docker Desktop и пересобрать images в активном store. Не использовать kind без загрузки локальных images в nodes.
```powershell
kubectl --context docker-desktop get nodes
kubectl --context docker-desktop get storageclass
powershell -ExecutionPolicy Bypass -File lab3\deploy.ps1
kubectl --context docker-desktop -n pad get pods,svc,deploy,pvc
```
`deploy.ps1` применяет namespace, Secrets из локальных файлов, Kustomize с ConfigMap, Deployment, Service, PVC. Ничего секретного в Git. Для проверки readiness:
```powershell
kubectl --context docker-desktop -n pad wait --for=condition=Available deployment --all --timeout=600s
kubectl --context docker-desktop -n pad get pods -o wide
kubectl --context docker-desktop -n pad get services
kubectl --context docker-desktop -n pad get deployments
kubectl --context docker-desktop -n pad get pvc
kubectl --context docker-desktop -n pad get configmap,secret
```
Если rag 0/1 Ready, проверить доступ к Ollama непосредственно из Pod:
```powershell
kubectl --context docker-desktop -n pad exec deploy/rag -- python -c "import os,urllib.request; print(urllib.request.urlopen(os.environ['OLLAMA_URL']+'/api/tags',timeout=10).read().decode())"
```
При ошибке проверить `kubectl --context docker-desktop -n pad describe pod -l app=rag`, `kubectl --context docker-desktop -n pad logs deploy/rag` и доступность Ollama. Не скрывать неисправность изменением readiness probe. После изменения ConfigMap нужно `kubectl --context docker-desktop -n pad rollout restart deployment/rag`.

В отдельном терминале:
```powershell
kubectl --context docker-desktop -n pad port-forward svc/gateway 8000:8000
```
В другом терминале выполнить smoke test:
```powershell
.\lab1\.venv\Scripts\python.exe -m lab2.smoke
kubectl --context docker-desktop -n pad logs deploy/gateway --tail=25
```
Открыть UI и Swagger по прежним адресам. Аккаунты здесь новые, потому что PVC кластера не используют базы Compose.

## 7. Масштабирование и self-healing
Оставить port-forward запущенным. Масштабировать stateless gateway:
```powershell
kubectl --context docker-desktop -n pad scale deployment/gateway --replicas=3
kubectl --context docker-desktop -n pad rollout status deployment/gateway --timeout=180s
kubectl --context docker-desktop -n pad get deployments
kubectl --context docker-desktop -n pad get pods -l app=gateway
kubectl --context docker-desktop -n pad get endpointslices -l kubernetes.io/service-name=gateway -o wide
```
Сделать скриншот 3/3 Ready. Удалить один Pod history (не gateway, чтобы port-forward не оборвался), Deployment создаст замену. PVC сохраняет данные:
```powershell
kubectl --context docker-desktop -n pad get pods -l app=history
kubectl --context docker-desktop -n pad delete pod -l app=history
kubectl --context docker-desktop -n pad rollout status deployment/history --timeout=180s
kubectl --context docker-desktop -n pad get pods -l app=history
```
Проверить старую историю в UI либо повторить smoke. Для наблюдения за заменой запустить `kubectl --context docker-desktop -n pad get pods -w` в отдельном терминале. После проверки вернуть gateway к одной реплике (если port-forward остановится, запустить его заново):
```powershell
kubectl --context docker-desktop -n pad scale deployment/gateway --replicas=1
```
Для остановки port-forward Ctrl+C. Для паузы кластера остановить Docker Desktop; не удалять namespace без необходимости, это удалит PVC и их данные.

## 8. API и проверка
Сохраняется API lab2: GET /health, /ready, /api/status; POST /api/auth/register, /api/auth/login, /api/rag/ask, /api/documents/refresh, /api/feedback; GET /api/users/me, /api/documents, /api/history, /api/history/{id}, /api/feedback; PUT /api/users/me. Защищённые endpoints требуют JWT. Swagger /docs. `lab2.smoke` выполняет реальные запросы и проверяет результат, источники, историю и оценку.

## 9. Configuration и ресурсные лимиты
ConfigMap `pad-config`: PAD_*_URL, PAD_RUNTIME, OLLAMA_URL, OLLAMA_MODEL. Secret `pad-secrets`: JWT и internal key; `pad-langfuse`: ключи tracing. Каждый Deployment: startup, liveness (/health), readiness (/ready) probes, resource requests/limits. RAG: 250m CPU / 768Mi request, 2500m CPU / 3Gi limit. Остальные: 50m CPU / 64Mi request, 1 CPU / 384Mi limit. Ресурсы выбраны как стартовые оценки, подлежат проверке на фактической машине. Ollama вне кластера использует свои ресурсы.

## 10. Результаты и выводы
До локального запуска доступны только статические проверки. Для отчёта сохранить фактический вывод Compose, Kubernetes, smoke tests, масштабирования и замены Pod. Не представлять ожидаемые результаты как измеренные. Сравнить 1 и 3 gateway replicas и объяснить почему не масштабируется SQLite слой. При завершении проверить `git status --short`, `git check-ignore lab3/.secrets.env lab3/.langfuse.env`, добавить lab3 и закоммитить. Не добавлять сырые ключи, runtime и локальные модели.

Методичка: https://github.com/Randwow/PAD
