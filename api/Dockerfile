FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY ustaad ./ustaad
RUN uv sync --frozen --no-dev

RUN useradd --system ustaad
USER ustaad
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=6 \
  CMD [".venv/bin/python", "-c", "import urllib.request as u; u.urlopen('http://localhost:8000/health')"]
CMD [".venv/bin/uvicorn", "ustaad.main:app", "--host", "0.0.0.0", "--port", "8000"]
