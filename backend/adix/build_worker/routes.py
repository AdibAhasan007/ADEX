"""Exact native-setup metadata routes; no build or acceptance endpoints."""

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict

from .readiness import WorkerReadinessError


class WorkerMetadataCheck(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


def install_routes(app):
    @app.get("/api/builders/worker/status")
    def worker_status():
        return app.state.build_worker.status()

    @app.post("/api/builders/worker/check")
    async def worker_check(body: WorkerMetadataCheck):
        try:
            return await app.state.build_worker.check()
        except WorkerReadinessError as error:
            raise HTTPException(409, str(error)) from None
