FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml .
COPY app ./app
RUN pip install --no-cache-dir .
RUN mkdir -p /app/data
ENV DATABASE_URL=sqlite+aiosqlite:////app/data/loopscout.db
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
