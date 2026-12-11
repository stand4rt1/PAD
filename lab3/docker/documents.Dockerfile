FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PAD_RUNTIME=/runtime
WORKDIR /app
RUN groupadd --gid 10001 pad && useradd --uid 10001 --gid 10001 --create-home pad && mkdir -p /runtime /opt/hf && chown -R pad:pad /runtime /opt/hf
COPY lab2/requirements.txt /tmp/lab2-requirements.txt
RUN pip install --no-cache-dir -r /tmp/lab2-requirements.txt
RUN pip install --no-cache-dir "requests>=2.32,<3" "beautifulsoup4>=4.12,<5"
COPY lab2/ /app/lab2/
COPY lab1/src/ /app/lab1/src/
COPY lab1/configs/ /app/lab1/configs/
COPY lab3/docker/seed/ /app/lab1/data/raw/
COPY lab3/docker/bootstrap.py /app/bootstrap.py
USER 10001:10001
EXPOSE 8004
CMD ["sh", "-c", "python /app/bootstrap.py && exec python -m uvicorn lab2.services.documents:app --host 0.0.0.0 --port 8004 --no-access-log"]
