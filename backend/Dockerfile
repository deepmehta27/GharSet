FROM python:3.12-slim AS packages
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/
WORKDIR /srv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

FROM python:3.12-slim
WORKDIR /srv
ENV PATH=/srv/.venv/bin:$PATH PYTHONUNBUFFERED=1
COPY --from=packages /srv/.venv .venv
# Only the app. No tests, no notes and no .env.
COPY app app
# Not root, so a break-in can't change the program.
USER nobody
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
