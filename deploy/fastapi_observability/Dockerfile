FROM python:3.12-slim

WORKDIR /app
COPY deploy/fastapi_observability/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

CMD ["uvicorn", "src.api.fastapi_orchestrator:app", "--host", "0.0.0.0", "--port", "8000"]
