# syntax=docker/dockerfile:1
FROM python:3.13-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project
COPY ai_pre_adjudication ai_pre_adjudication
# --refresh-package: uv keeps built packages and never notices a change in our own code otherwise.
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-editable --refresh-package ai-pre-adjudication

FROM python:3.13-slim
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
COPY --from=build /app/.venv /app/.venv
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "ai_pre_adjudication.main"]
