from contextlib import asynccontextmanager

from fastapi import FastAPI
import uvicorn
from pymongo import AsyncMongoClient
from config import settings

from apps.todo.routers import router as todo_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.mongodb_client = AsyncMongoClient(
        settings.DB_URL,
        appName="farm-intro-api",
    )
    app.mongodb = app.mongodb_client[settings.DB_NAME]
    yield
    app.mongodb_client.close()


app = FastAPI(
    title="FARM Intro Task API",
    description=(
        "API for creating, retrieving, updating, and deleting tasks. "
        "Interactive documentation is available at /docs and the OpenAPI schema at /openapi.json."
    ),
    version="1.0.0",
    openapi_tags=[{"name": "tasks", "description": "Task management operations."}],
    lifespan=lifespan,
)

app.include_router(todo_router, tags=["tasks"], prefix="/task")


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        reload=settings.DEBUG_MODE,
        port=settings.PORT,
    )
