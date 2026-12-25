"""Builds the web app."""

from contextlib import asynccontextmanager
from importlib.resources import files
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .. import __version__
from .account import Account
from .jobs import Jobs
from .library import router as library
from .security import Guard
from .telegram_api import router as telegram_api

ASSETS = {
    "index.html": "text/html; charset=utf-8",
    "app.js": "text/javascript; charset=utf-8",
    "app.css": "text/css; charset=utf-8",
    "vazirmatn-arabic.woff2": "font/woff2",
    "vazirmatn-latin.woff2": "font/woff2",
    "icon.svg": "image/svg+xml",
}


class Login(BaseModel):
    password: str


def create_app(
    folder: Path,
    *,
    token: str,
    password: str | None = None,
    demo: bool = False,
    telegram_factory=None,
) -> FastAPI:

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.account = Account(telegram_factory)
        app.state.jobs = Jobs(app.state.folder, app.state.account)
        if not demo:
            app.state.jobs.start()
        try:
            yield
        finally:
            await app.state.jobs.stop()
            await app.state.account.close()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.folder = Path(folder)
    app.state.demo = demo
    app.state.jobs = None
    app.add_middleware(Guard, token=token, password=password)
    app.include_router(library)
    app.include_router(telegram_api)

    def local(request: Request) -> bool:
        return bool(request.client) and request.client.host in ("127.0.0.1", "::1")

    @app.get("/api/session")
    def session(request: Request):
        return {"signed_in": request.state.guard.signed_in(request), "password": password is not None}

    @app.post("/api/login")
    def login(body: Login, request: Request):
        guard = request.state.guard
        status = guard.try_password(request.client.host, body.password)
        if status == 429:
            raise HTTPException(429, "چند بار اشتباه شد. یک دقیقه صبر کن.")
        if status != 204:
            raise HTTPException(401, "رمز درست نیست.")
        response = Response(status_code=204)
        guard.sign_in(response)
        return response

    @app.get("/api/state")
    def state(request: Request):
        return {"version": __version__, "demo": demo, "local": local(request), "lan": password is not None}

    @app.get("/{name:path}")
    def asset(name: str = ""):
        name = name or "index.html"
        if name not in ASSETS:
            raise HTTPException(404)
        path = Path(str(files("tel_extraction") / "web" / name))
        if not path.is_file():
            raise HTTPException(404)
        return FileResponse(path, media_type=ASSETS[name], headers={"cache-control": "no-cache"})

    return app
