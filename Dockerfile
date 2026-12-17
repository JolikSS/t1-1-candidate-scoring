FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt requirements-parser.txt requirements-lock-linux-py312.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt -c requirements-lock-linux-py312.txt \
    && useradd --create-home app \
    && install -d -o app -g app /app/data

COPY . .
USER app

CMD ["python", "-m", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
