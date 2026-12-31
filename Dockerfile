# The web page and its API. Model weights and saved pools stay outside the image: see compose.yaml.

FROM node:24-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim AS python
COPY --from=ghcr.io/astral-sh/uv:0.11.21 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
# "cpu", or "gpu" for NVIDIA cards.
ARG TORCH=cpu
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --extra api --extra "$TORCH"
COPY README.md ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable --extra api --extra "$TORCH"

FROM python:3.11-slim
RUN useradd --create-home --uid 1000 app && install -d -o app -g app /app /app/data
WORKDIR /app
COPY --from=python /app/.venv ./.venv
COPY --from=web /web/dist ./web/dist
# Models are read from /app/models and never downloaded.
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 HF_HUB_OFFLINE=1 HF_HOME=/tmp/huggingface
USER app
EXPOSE 8001
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --start-interval=2s \
    CMD ["python", "-c", "import urllib.request as r; r.urlopen('http://127.0.0.1:8001/api/ready', timeout=4)"]
# 0.0.0.0 is needed inside a container. Which computers can reach it is decided by the published port.
CMD ["cmatch", "serve", "--host", "0.0.0.0", "--port", "8001"]
