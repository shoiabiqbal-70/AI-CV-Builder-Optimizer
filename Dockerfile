# Stage 1: build the React frontend into plain HTML, CSS and JavaScript.
FROM node:22-slim AS frontend
WORKDIR /build
COPY frontend/package.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: the Python service, which also serves the built frontend.
FROM python:3.12-slim
# These fonts let the PDF print names in many languages. Carlito matches Calibri, Liberation matches Times.
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core fonts-crosextra-carlito fonts-liberation && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY --from=frontend /build/dist ./frontend/dist
# Run as a normal user, so a security hole would not give root access.
RUN useradd --create-home web && mkdir -p data && chown web data
USER web
ENV PORT=8000
# The proxy flags let the rate limiter see the visitor's address instead of Render's.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*' --no-access-log"]
