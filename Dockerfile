FROM node:24-bookworm-slim AS miniapp
WORKDIR /app/miniapp
COPY miniapp/package.json miniapp/package-lock.json ./
COPY miniapp/vendor ./vendor
RUN npm ci --include=dev --no-audit --no-fund
COPY miniapp ./
ARG VITE_BOT_USERNAME=ALMAZ_examen_Bot
ENV VITE_API_BASE_URL="" VITE_BOT_USERNAME=$VITE_BOT_USERNAME
RUN npm run verify-vendor && npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . ./
COPY --from=miniapp /app/miniapp/dist ./miniapp/dist
CMD ["python", "-m", "railway_start"]
