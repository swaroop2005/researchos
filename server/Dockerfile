FROM python:3.12-slim

WORKDIR /workspace
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY server/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY server /workspace/server
COPY packs /workspace/packs
COPY alembic.ini /workspace/alembic.ini
CMD ["uvicorn", "server.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
