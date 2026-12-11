FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PAD_RUNTIME=/runtime
WORKDIR /app
RUN groupadd --gid 10001 pad && useradd --uid 10001 --gid 10001 --create-home pad && mkdir -p /runtime /opt/hf && chown -R pad:pad /runtime /opt/hf
COPY lab2/requirements.txt /tmp/lab2-requirements.txt
RUN pip install --no-cache-dir -r /tmp/lab2-requirements.txt
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY lab1/requirements.txt /tmp/lab1-requirements.txt
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.9.1 && pip install --no-cache-dir -r /tmp/lab1-requirements.txt 'torch==2.9.1'
ENV HF_HOME=/opt/hf TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
USER 10001:10001
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-small-en-v1.5', device='cpu')"
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
COPY lab2/ /app/lab2/
COPY lab1/src/ /app/lab1/src/
COPY lab1/configs/ /app/lab1/configs/
USER 10001:10001
EXPOSE 8003
CMD ["python", "-m", "uvicorn", "lab2.services.rag:app", "--host", "0.0.0.0", "--port", "8003", "--no-access-log"]
