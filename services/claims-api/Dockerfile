# syntax=docker/dockerfile:1
FROM python:3.13-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
# The same folders as in the repository, because pyproject.toml points to ../../shared/eventkit.
COPY --from=eventkit . /repo/shared/eventkit
WORKDIR /repo/services/claims-api
ENV UV_PROJECT_ENVIRONMENT=/app/.venv
COPY pyproject.toml uv.lock ./
# --refresh-package: uv keeps built packages and never notices a change in our own code otherwise.
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project --no-editable --refresh-package eventkit
COPY claims_api claims_api
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-editable --refresh-package claims-api

FROM python:3.13-slim
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
# The same image also changes the database: alembic upgrade head
COPY alembic.ini ./
COPY migrations migrations
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "claims_api.main"]
