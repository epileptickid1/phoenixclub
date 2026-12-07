import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.staticfiles import StaticFiles

from .schema import Change, Login
from .store import SESSION_SECONDS, Store, StudioError


ROOT = Path(__file__).resolve().parents[1]
COOKIE = "phoenix_collaboration_demo"
MAX_BODY = 24 * 1024


async def parse_request[Model: BaseModel](request: Request, model: type[Model]) -> Model:
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise StudioError(415, "json_required")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BODY:
            raise StudioError(413, "payload_too_large")
        body.extend(chunk)
    try:
        return model.model_validate_json(body)
    except ValidationError as error:
        raise StudioError(422, "invalid_action") from error


def create_app(database: Path, *, port: int = 18101) -> FastAPI:
    store = Store(database)
    origins = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            await run_in_threadpool(store.initialize)
            app.state.changed = asyncio.Condition()
            app.state.versions = {}
            yield
        finally:
            await run_in_threadpool(store.close)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])

    @app.middleware("http")
    async def local_requests(request: Request, call_next) -> Response:
        origin = request.headers.get("origin")
        if (origin and origin not in origins) or (
            request.method not in {"GET", "HEAD"} and origin not in origins
        ) or request.headers.get("sec-fetch-site") == "cross-site":
            response = JSONResponse({"detail": "origin_forbidden"}, status_code=403)
        else:
            response = await call_next(request)
        if request.url.path.startswith("/api/") or request.url.path == "/":
            response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(StudioError)
    async def handle_studio_error(_request: Request, error: StudioError) -> JSONResponse:
        return JSONResponse({"detail": error.code}, status_code=error.status)

    def authenticated(request: Request) -> str:
        return store.user(request.cookies.get(COOKIE))

    @app.get("/api/health")
    def health() -> dict:
        return {"service": "studio", "status": "ok"}

    @app.post("/api/session")
    async def login(request: Request, response: Response) -> dict:
        form = await parse_request(request, Login)
        token = await run_in_threadpool(store.login, form.name, form.password)
        await run_in_threadpool(store.logout, request.cookies.get(COOKIE))
        response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="strict")
        return store.profile(form.name)

    @app.get("/api/session")
    def session(user: Annotated[str, Depends(authenticated)]) -> dict:
        return store.profile(user)

    @app.delete("/api/session", status_code=204)
    def logout(request: Request) -> Response:
        store.logout(request.cookies.get(COOKIE))
        response = Response(status_code=204)
        response.delete_cookie(COOKIE, httponly=True, samesite="strict")
        return response

    @app.get("/api/rooms/{room}", response_model=None)
    async def snapshot(
        request: Request,
        room: str,
        user: Annotated[str, Depends(authenticated)],
        after: Annotated[int, Query(ge=-1, le=2**53 - 1)] = -1,
    ) -> dict | Response:
        current = await run_in_threadpool(store.snapshot, user, room, after)
        if current["version"] != after:
            return current
        async with app.state.changed:
            try:
                await asyncio.wait_for(
                    app.state.changed.wait_for(lambda: app.state.versions.get(room, -1) > after), timeout=12
                )
            except TimeoutError:
                pass
        await run_in_threadpool(authenticated, request)
        current = await run_in_threadpool(store.snapshot, user, room, after)
        return Response(status_code=204) if current["version"] == after else current

    @app.post("/api/rooms/{room}/changes")
    async def change(request: Request, room: str, user: Annotated[str, Depends(authenticated)]) -> dict:
        operation = await parse_request(request, Change)
        result = await run_in_threadpool(store.change, user, room, operation.model_dump(mode="json"))
        async with app.state.changed:
            app.state.versions[room] = max(app.state.versions.get(room, -1), result["state"]["version"])
            app.state.changed.notify_all()
        return result

    @app.get("/", response_class=FileResponse)
    def index() -> FileResponse:
        return FileResponse(ROOT / "dist" / "index.html")

    app.mount("/assets", StaticFiles(directory=ROOT / "dist" / "assets", check_dir=False), name="assets")
    return app


app = create_app(Path(os.environ.get("STUDIO_DB", ROOT / ".data" / "studio.sqlite3")))
