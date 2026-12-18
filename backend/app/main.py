import asyncio
import csv
import io
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from secrets import compare_digest
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse, FileResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict, StrictBool

from .audit import Audit
from .aws import AWS
from .session import Store
from .settings import Settings, ROLE, PRINCIPAL

ROOT = Path(__file__).resolve().parents[2]
COOKIE = "cloudoptix_session"


class Verify(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role_arn: str = Field(max_length=128)


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid")
    regions: list[str] = Field(min_length=1, max_length=2)
    consent: StrictBool
    months: int = Field(default=6, ge=2, le=6)
    snapshot_days: int = Field(default=90, ge=30, le=3650)
    cpu_threshold: float = Field(default=5, ge=1, le=20)
    extensions: StrictBool = False


def safe_cell(value):
    value = str(value)
    if value.lstrip().lstrip('\uFEFF').lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def create_app(config=None, adapter=None):
    config = config or Settings.from_env()
    adapter = adapter or AWS(config)
    store = Store(config)

    @asynccontextmanager
    async def lifespan(_app):
        async def clean():
            while True:
                store.purge()
                await asyncio.sleep(15)
        task = asyncio.create_task(clean())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            for session in list(store.sessions.values()):
                store.drop(session)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store = store

    @app.middleware("http")
    async def policies(request: Request, call_next):
        if request.url.path.startswith("/api/") and request.method not in ("GET", "HEAD"):
            if request.headers.get("origin") != config.origin:
                response = JSONResponse({"detail": "Origin rejected."}, 403)
            elif request.headers.get("transfer-encoding") or not request.headers.get("content-length", "").isdigit():
                response = JSONResponse({"detail": "Content length required."}, 411)
            elif int(request.headers["content-length"]) > 4096:
                response = JSONResponse({"detail": "Request too large."}, 413)
            else:
                response = await call_next(request)
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        if config.secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request, _exc):
        return JSONResponse({"detail": "Invalid request."}, 422)

    def cookie(response, session):
        response.set_cookie(COOKIE, session.sid, httponly=True, secure=config.secure,
                            samesite="strict", max_age=config.absolute, path="/")

    def get(request, connected=False, touch=True):
        s = store.get(request.cookies.get(COOKIE), connected, touch)
        if s.target and not adapter.available():
            store.drop(s)
            raise HTTPException(401, "Platform identity unavailable; reconnect required.")
        return s

    def csrf(request, session):
        if not compare_digest(request.headers.get("x-csrf-token", ""), session.csrf):
            raise HTTPException(403, "CSRF verification failed.")

    def rate(request):
        store.rate(request.client.host if request.client else "unknown")

    def status(s=None):
        if not s:
            return {"state": "disconnected", "connection_available": adapter.available()}
        return {"state": "connected" if s.target else "pending", "csrf": s.csrf,
                "account": s.account or None, "regions": s.regions,
                "external_id": s.external if not s.target else None,
                "principal": config.principal if not s.target else None,
                "expires_at": s.target.expires.isoformat() if s.target else None,
                "connection_available": adapter.available()}

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/connect/status")
    def connection_status(request: Request):
        try:
            with store.lock:
                return status(get(request, touch=False))
        except HTTPException:
            return status()

    @app.post("/api/connect/start")
    def start(request: Request, response: Response):
        rate(request)
        if not adapter.available() or not PRINCIPAL.fullmatch(config.principal):
            raise HTTPException(503, "Connection unavailable. Operator approval and temporary identity required.")
        with store.lock:
            store.purge()
            old = store.sessions.get(request.cookies.get(COOKIE))
            if old:
                csrf(request, old)
            s = store.start(old)
            cookie(response, s)
            return status(s)

    @app.get("/api/template")
    def template(request: Request):
        with store.lock:
            s = get(request)
            if s.target:
                raise HTTPException(409, "Start a new connection to generate a template.")
            content = (ROOT / "infra/customer-role.yaml").read_text(encoding="utf-8")
            content = content.replace("__PLATFORM_PRINCIPAL__", config.principal).replace("__EXTERNAL_ID__", s.external)
            return PlainTextResponse(content, media_type="application/yaml",
                                     headers={"Content-Disposition": 'attachment; filename="cloudoptix-role.yaml"'})

    @app.post("/api/connect/verify")
    def verify(body: Verify, request: Request, response: Response):
        rate(request)
        with store.lock:
            s = get(request)
            csrf(request, s)
            match = ROLE.fullmatch(body.role_arn)
            if not match or match[1] not in config.accounts:
                raise HTTPException(403, "Invalid role ARN or account outside pilot allowlist.")
            if s.target or s.busy or not store.slots.acquire(blocking=False):
                raise HTTPException(409, "Connection already active or busy.")
            try:
                store.reserve_verification(s, match[1])
            except HTTPException:
                store.slots.release()
                raise
            s.busy = True
            external = s.external
        try:
            target, regions = adapter.connect(body.role_arn, external, lambda: store.check(s))
            with store.lock:
                store.check(s)
                if target.expires <= datetime.now(timezone.utc):
                    raise HTTPException(403, "Credentials already expired.")
                s.target, s.account, s.regions = target, match[1], regions
                store.rotate(s)
                cookie(response, s)
                return status(s)
        finally:
            with store.lock:
                s.busy = False
                store.slots.release()

    @app.post("/api/connect/disconnect")
    def disconnect(request: Request, response: Response):
        with store.lock:
            s = get(request)
            csrf(request, s)
            store.drop(s)
            response.delete_cookie(COOKIE, path="/", secure=config.secure, httponly=True, samesite="strict")
        return {"state": "disconnected"}

    @app.post("/api/audits")
    def audit(options: Options, request: Request):
        rate(request)
        with store.lock:
            s = get(request, True)
            csrf(request, s)
            if not options.consent:
                raise HTTPException(403, "Explicit consent is required.")
            if len(set(options.regions)) != len(options.regions) or not set(options.regions) <= set(s.regions):
                raise HTTPException(422, "Select up to two enabled regions.")
            if s.busy or not store.slots.acquire(blocking=False):
                raise HTTPException(429, "Audit capacity reached.")
            try:
                store.reserve_audit(s.account)
            except HTTPException:
                store.slots.release()
                raise
            s.busy = True
            worker = Audit(store, s, s.target, s.account)
        try:
            result = worker.run(options)
            with store.lock:
                store.check(s)
                s.result = result
                return result
        finally:
            with store.lock:
                s.busy = False
                store.slots.release()

    @app.get("/api/audits/current")
    def current(request: Request):
        with store.lock:
            return {"result": get(request, True).result}

    @app.get("/api/audits/current/export.csv")
    def export(request: Request):
        with store.lock:
            s = get(request, True)
            if s.result is None:
                raise HTTPException(404, "Run an audit before exporting.")
            stream = io.StringIO()
            fields = ["kind", "region", "resource", "state", "evidence", "observed", "review", "savings"]
            writer = csv.writer(stream)
            writer.writerow(fields)
            for row in s.result["findings"]:
                writer.writerow([safe_cell(row[k]) for k in fields])
            return PlainTextResponse(stream.getvalue(), media_type="text/csv",
                                     headers={"Content-Disposition": 'attachment; filename="cloudoptix-findings.csv"'})

    dist = ROOT / "frontend/dist"
    if dist.is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/")
        def index():
            return FileResponse(dist / "index.html")

    return app


app = create_app()

