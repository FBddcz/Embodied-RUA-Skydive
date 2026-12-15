from __future__ import annotations

import asyncio
import base64
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .session import CockpitSession, ControlError


class Control(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    session_id: str = Field(min_length=1, max_length=64)
    owner: str = Field(min_length=16, max_length=64)


class Resume(Control):
    generation: int = Field(ge=0)


class Command(Resume):
    command_id: str = Field(min_length=1, max_length=64)
    action: str = Field(min_length=1, max_length=40)
    frame_id: int = Field(ge=1)


class Reset(Control):
    task: str = Field(default="transfer", min_length=1, max_length=40)
    seed: int = Field(default=0, ge=0, le=99999)


def create_cockpit_app(task="transfer", seed=0, *, session_factory=CockpitSession):
    @asynccontextmanager
    async def lifespan(app):
        app.state.cockpit = session_factory(task=task, seed=seed)
        try:
            yield
        finally:
            app.state.cockpit.close()

    app = FastAPI(title="Embodied RUA · Skydive cockpit", lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]"])

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if request.method == "POST":
            origin = request.headers.get("origin")
            if request.headers.get("x-cockpit-request") != "1" or (origin and origin != str(request.base_url).rstrip("/")):
                return JSONResponse({"detail": "仅接受本地驾驶舱的同源控制请求"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
            "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        return response

    @app.exception_handler(ControlError)
    async def control_error(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=exc.status)

    @app.exception_handler(ValueError)
    async def value_error(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=422)

    @app.get("/api/state")
    def state():
        return app.state.cockpit.snapshot()

    @app.get("/api/events")
    async def events(request: Request):
        async def stream():
            while not await request.is_disconnected():
                snapshot = app.state.cockpit.snapshot()
                yield "data: " + json.dumps(snapshot, ensure_ascii=False) + "\n\n"
                await asyncio.sleep(.1)
        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"X-Accel-Buffering": "no"})

    @app.get("/api/cameras")
    def cameras():
        session = app.state.cockpit
        if session.camera is None:
            return JSONResponse({"detail": "相机未启用"}, status_code=503)
        frame, error = session.camera.snapshot()
        if error or not frame or frame["session_id"] != session.id:
            return JSONResponse({"detail": error or "正在准备相机"}, status_code=503)
        return {"session_id": frame["session_id"], "frame_id": frame["frame_id"],
                "images": {view: "data:image/png;base64," + base64.b64encode(image).decode("ascii")
                           for view, image in frame["images"].items()}}

    @app.post("/api/claim")
    def claim(value: Control):
        return app.state.cockpit.claim(**value.model_dump())

    @app.post("/api/heartbeat")
    def heartbeat(value: Control):
        return app.state.cockpit.heartbeat(**value.model_dump())

    @app.post("/api/resume")
    def resume(value: Resume):
        return app.state.cockpit.resume(**value.model_dump())

    @app.post("/api/command")
    def command(value: Command):
        return app.state.cockpit.submit(**value.model_dump())

    @app.post("/api/stop")
    def stop(value: Control):
        return app.state.cockpit.stop(**value.model_dump())

    @app.post("/api/release")
    def release(value: Control):
        return app.state.cockpit.release(**value.model_dump())

    @app.post("/api/reset")
    def reset(value: Reset):
        return app.state.cockpit.reset(**value.model_dump())

    @app.get("/api/export")
    def export():
        return JSONResponse(app.state.cockpit.export(), headers={
            "Content-Disposition": 'attachment; filename="cockpit-session.json"'})

    app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="cockpit")
    return app
