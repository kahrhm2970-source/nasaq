FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CULTURAMATCH_DB=/app/runtime/demo.sqlite
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home nasaq && mkdir /app/runtime && chown nasaq:nasaq /app/runtime
COPY --chown=nasaq:nasaq agent/ ./agent/
COPY --chown=nasaq:nasaq backend/ ./backend/
COPY --chown=nasaq:nasaq matching/ ./matching/
COPY --chown=nasaq:nasaq nasaq_contract/ ./nasaq_contract/
COPY --chown=nasaq:nasaq data/ ./data/
COPY --chown=nasaq:nasaq 02_Synthetic_Data/derived/pdf_reference_data.json ./02_Synthetic_Data/derived/pdf_reference_data.json
COPY --from=frontend --chown=nasaq:nasaq /build/dist ./frontend/dist
USER nasaq
EXPOSE 8000
CMD ["sh", "-c", "python -m backend.app.db.seed --dataset all > /dev/null && exec python -m uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
