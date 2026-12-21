FROM python:3.11-slim
ENV PYTHONUTF8=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2
WORKDIR /app
COPY requirements.lock.txt .
RUN pip install --no-cache-dir -r requirements.lock.txt
COPY . .
CMD ["sh", "-c", "python -m scripts.bootstrap && python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000"]
