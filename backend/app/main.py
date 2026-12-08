from fastapi import FastAPI

from app.api.routes import extract, health, jobs

app = FastAPI(title="HLS Downloader API", docs_url="/api/docs", openapi_url="/api/openapi.json")

app.include_router(health.router, prefix="/api")
app.include_router(extract.router, prefix="/api")
app.include_router(jobs.router, prefix="/api")