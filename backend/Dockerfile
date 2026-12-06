FROM python:3.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app/backend
COPY backend/pyproject.toml .
COPY backend/app ./app
RUN pip install --no-cache-dir .

FROM base AS test
COPY backend/tests ./tests
COPY --from=deploy_src . /app/deploy
COPY README.md /app/README.md
COPY docs/screenshots /app/docs/screenshots
RUN pip install --no-cache-dir '.[test]'
CMD ["python", "-m", "pytest", "-q"]

FROM base AS runtime
RUN useradd --create-home service && mkdir -p /app/manifests && chown service /app/manifests
USER service
EXPOSE 8000
# Manifests are baked in at build time (compose) or supplied as a ConfigMap in Kubernetes.
COPY --from=manifests_src . /app/manifests
ENV MANIFEST_DIR=/app/manifests
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
