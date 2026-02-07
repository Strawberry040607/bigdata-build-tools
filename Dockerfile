# ============================================================
# Stage 1: Build Frontend (Vue3 + Vite)
# ============================================================
FROM node:20-alpine AS frontend-build

WORKDIR /build

# Use China npm mirror
RUN npm config set registry https://registry.npmmirror.com

# Install dependencies first (layer cache)
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --silent

# Build production bundle
COPY frontend/ ./
RUN npm run build

# ============================================================
# Stage 2: Python Backend + Frontend Static Files
# ============================================================
FROM python:3.12-slim

WORKDIR /app

# Use China Debian mirror (Aliyun)
RUN sed -i 's|deb.debian.org|mirrors.aliyun.com|g' /etc/apt/sources.list.d/debian.sources

# System dependencies for cryptography, paramiko, etc.
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libffi-dev && \
    rm -rf /var/lib/apt/lists/*

# Install Python dependencies (layer cache) with China mirror
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    -i https://mirrors.aliyun.com/pypi/simple/ \
    --trusted-host mirrors.aliyun.com && \
    rm -rf /root/.cache/pip

# Copy backend source code
COPY backend/ ./

# Copy frontend build output → static/dist/
COPY --from=frontend-build /build/dist ./static/dist

# Create persistent data directory
RUN mkdir -p /data

# ── Environment ──
ENV DATA_DIR=/data
ENV DATABASE_URL=sqlite+aiosqlite:////data/deployer.db
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
