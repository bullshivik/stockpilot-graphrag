FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN adduser --disabled-password --gecos "" --uid 1000 appuser

COPY pyproject.toml README.md product-requirements.md ./
COPY sample-data ./sample-data
COPY src ./src

# Editable install preserves PROJECT_ROOT (/app) resolution for sample-data & PRD chunks
RUN pip install --no-cache-dir -e ".[graphrag]" && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 7860

CMD ["uvicorn", "stockpilot.main:app", "--host", "0.0.0.0", "--port", "7860"]
