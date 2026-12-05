from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.agent.errors import AssistantError
from app.api.routes import router
from app.config import Settings, get_settings
from app.database.seed import initialize_database


def create_app(settings: Settings | None = None) -> FastAPI:
    configuration = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application):
        initialize_database(configuration.database_path)
        yield

    application = FastAPI(title="Database AI Assistant", version="1.0.0", lifespan=lifespan)
    application.state.settings = configuration

    @application.exception_handler(AssistantError)
    async def assistant_error_handler(request: Request, error: AssistantError):
        return JSONResponse(status_code=error.status_code,
                            content={"detail": str(error), "code": error.code})

    application.include_router(router)
    return application


app = create_app()
