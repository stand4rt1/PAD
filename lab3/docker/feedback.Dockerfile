FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PAD_RUNTIME=/runtime
WORKDIR /app
RUN groupadd --gid 10001 pad && useradd --uid 10001 --gid 10001 --create-home pad && mkdir -p /runtime /opt/hf && chown -R pad:pad /runtime /opt/hf
COPY lab2/requirements.txt /tmp/lab2-requirements.txt
RUN pip install --no-cache-dir -r /tmp/lab2-requirements.txt
COPY lab2/ /app/lab2/
USER 10001:10001
EXPOSE 8006
CMD ["python", "-m", "uvicorn", "lab2.services.feedback:app", "--host", "0.0.0.0", "--port", "8006", "--no-access-log"]
