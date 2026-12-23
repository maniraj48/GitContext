# Single-container image for Hugging Face Spaces (port 7860).
# Builds the frontend, then FastAPI serves it together with the API.

FROM node:20-alpine AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install
COPY frontend/ ./
# Same origin: API calls go to /repos, /auth, ... directly.
ENV VITE_API_BASE_URL=""
RUN npm run build

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY --from=frontend /build/dist ./frontend_dist

ENV GITCONTEXT_DATA_DIR=/app/data \
    SERVE_FRONTEND_DIR=/app/frontend_dist \
    VECTOR_BACKEND=memory \
    EMBEDDING_BACKEND=hashing
EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
