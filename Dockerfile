FROM node:22-slim AS web-build
WORKDIR /app/apps/web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci
COPY apps/web/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
WORKDIR /app
ENV PYTHONUTF8=1 PYTHONUNBUFFERED=1
COPY --from=denoland/deno:bin-2.9.10 /deno /usr/local/bin/deno
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY services/ ./services/
COPY benchmarks/ ./benchmarks/
COPY --from=web-build /app/apps/web/dist/ ./apps/web/dist/
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn services.verifier_api.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
