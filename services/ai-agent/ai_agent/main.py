"""API entry point: uvicorn ai_agent.main:app"""

from fastapi import FastAPI


def create_app() -> FastAPI:
    app = FastAPI(title="AI Agent API", version="1.0.0")

    @app.get("/health/live", operation_id="live", tags=["operations"])
    async def live() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
