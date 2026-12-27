"""
FastAPI application for Lavender.
Provides REST APIs, SSE telemetry, and serves the production React SPA bundle.
"""
import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from server.auth.deps import get_current_session
from server.auth.session import UserSession, session_store
from server.core.config import (
    APP_VERSION,
    CORS_ORIGINS,
    DEBUG,
    REQUIRE_AUTH_FOR_HOMEPAGE,
    SAFE_SPA_ROUTES,
)

logger = logging.getLogger(__name__)

DEVICE_API_PREFIX = "/api/device"
LEGACY_TAG = "Legacy"
CACHE_CONTROL_HEADER = "Cache-Control"
NO_CACHE_VALUE = "no-cache, no-store, must-revalidate"


async def _periodic_session_cleanup():
    """Background task running every 5 minutes to purge idle sessions."""
    while True:
        try:
            await asyncio.sleep(300)
            await session_store.cleanup_idle()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Unexpected error in periodic session cleanup background task")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager handling background tasks and session seeding."""
    cleanup_task = asyncio.create_task(_periodic_session_cleanup())

    # Pre-seed active session for current local user — DEVELOPMENT ONLY
    if DEBUG:
        try:
            import getpass
            import pwd

            from server.auth.bridge import get_local_user_info
            cur_user = getpass.getuser()
            pw = pwd.getpwnam(cur_user)
            try:
                user_info = get_local_user_info(cur_user)
                groups = user_info.get("groups", [])
            except Exception:
                groups = [cur_user]
            is_root = (pw.pw_uid == 0 or cur_user == "root")
            dev_sid = "dev-session-active"
            session_store._sessions[dev_sid] = UserSession(
                session_id=dev_sid,
                username=cur_user,
                uid=pw.pw_uid,
                gid=pw.pw_gid,
                home=pw.pw_dir,
                shell=pw.pw_shell,
                groups=groups,
                is_admin=is_root,
            )
        except Exception:
            pass

    yield
    cleanup_task.cancel()
    try:
        await cleanup_task
    except asyncio.CancelledError:
        current = asyncio.current_task()
        if not cleanup_task.cancelled() or (current is not None and current.cancelling() > 0):
            raise


app = FastAPI(
    title="Lavender",
    description="Web UI for Linux system management and device monitoring",
    version=APP_VERSION,
    lifespan=lifespan,
)

# Trust all hosts since we bind to 0.0.0.0
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["*"])

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS if CORS_ORIGINS else [],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Attach rate limiter to app state
from server.api.auth import limiter as auth_limiter  # noqa: E402

app.state.limiter = auth_limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Frontend production dist directory
dist_dir = os.path.join(os.path.dirname(__file__), "dist")
assets_dir = os.path.join(dist_dir, "assets")

if os.path.isdir(assets_dir):
    app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")


# Middleware: session resolution and cache control
@app.middleware("http")
async def _app_middleware(request: Request, call_next):
    """HTTP middleware resolving active sessions and applying cache headers."""
    # Resolve session from cookie and attach to request.state
    await get_current_session(request)

    response = await call_next(request)
    if request.url.path.startswith("/assets/"):
        response.headers[CACHE_CONTROL_HEADER] = "public, max-age=31536000, immutable"
    elif request.url.path == "/" or request.url.path.endswith(".html"):
        response.headers[CACHE_CONTROL_HEADER] = NO_CACHE_VALUE
    return response


# Import route modules after app creation
from server.api import auth, device, live, network, packages, power, storage, system, users  # noqa: E402

# Register domain API routers
app.include_router(auth.router, prefix="/api", tags=["Auth"])
app.include_router(device.router, prefix=DEVICE_API_PREFIX, tags=["Device"])
app.include_router(system.router, prefix="/api/system", tags=["System"])
app.include_router(network.router, prefix="/api/network", tags=["Network"])
app.include_router(packages.router, prefix="/api/packages", tags=["Packages"])
app.include_router(power.router, prefix="/api/power", tags=["Power"])
app.include_router(users.router, prefix="/api/users", tags=["Users"])
app.include_router(storage.router, prefix="/api/storage", tags=["Storage"])
app.include_router(live.router, prefix="/api", tags=["Live"])

# Backward-compatibility aliases for legacy scripts and tools
app.include_router(auth.router, include_in_schema=False)
app.include_router(network.router, prefix=DEVICE_API_PREFIX, tags=[LEGACY_TAG], include_in_schema=False)
app.include_router(packages.router, prefix=DEVICE_API_PREFIX, tags=[LEGACY_TAG], include_in_schema=False)
app.include_router(power.router, prefix=DEVICE_API_PREFIX, tags=[LEGACY_TAG], include_in_schema=False)
app.include_router(users.router, prefix=DEVICE_API_PREFIX, tags=[LEGACY_TAG], include_in_schema=False)
app.include_router(system.router, prefix="/api", tags=[LEGACY_TAG], include_in_schema=False)


def _serve_spa_index() -> Response:
    """Serve the compiled React SPA index.html or a fallback instructions page."""
    index_file = os.path.join(dist_dir, "index.html")
    if os.path.isfile(index_file):
        response = FileResponse(index_file, media_type="text/html")
        response.headers[CACHE_CONTROL_HEADER] = NO_CACHE_VALUE
        return response

    return HTMLResponse(
        content="""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Lavender — Build Required</title>
</head>
<body style="font-family: sans-serif; background: #0d0d14; color: #f1f5f9; padding: 40px; text-align: center;">
  <h1 style="color: #a78bfa;">Lavender Dashboard</h1>
  <p>Frontend production bundle not found in <code>server/dist</code>.</p>
  <p>Signing in and navigating the dashboard requires the compiled React SPA.</p>
  <p>Run <code>bun run build</code> inside the <code>frontend/</code> directory to compile the React SPA.</p>
</body>
</html>""",
        status_code=200,
        media_type="text/html",
    )


# Root dashboard view
@app.get("/", response_class=FileResponse, summary="Root dashboard view")
async def root_view(request: Request) -> Response:
    """Serve root dashboard view or redirect unauthenticated visitors if locked."""
    if REQUIRE_AUTH_FOR_HOMEPAGE:
        session = getattr(request.state, "session", None)
        if not session:
            return RedirectResponse(url="/login?next=/")
    return _serve_spa_index()


# Login page view (redirects to home if already authenticated)
@app.get("/login", response_class=FileResponse, summary="Sign in view")
async def login_view(request: Request) -> Response:
    """Serve sign-in view or redirect to destination if already authenticated."""
    session = getattr(request.state, "session", None)
    if session:
        raw_next = request.query_params.get("next", "/")
        clean_path = raw_next.strip().split("?")[0].split("#")[0] if isinstance(raw_next, str) else "/"
        return RedirectResponse(url=SAFE_SPA_ROUTES.get(clean_path, "/"))
    return _serve_spa_index()


ROOT_STATIC_FILES = {
    "favicon.ico": "favicon.ico",
    "robots.txt": "robots.txt",
    "manifest.json": "manifest.json",
    "apple-touch-icon.png": "apple-touch-icon.png",
}


# Catch-all SPA fallback route for client-side React Router navigation
@app.get("/{path:path}", response_class=FileResponse, include_in_schema=False)
async def spa_fallback(path: str) -> Response:
    """Catch-all SPA fallback route for client-side React Router navigation."""
    # Do not intercept API, auth, or asset routes that 404
    if path.startswith("api/") or path.startswith("auth/") or path.startswith("assets/"):
        raise HTTPException(status_code=404, detail="Endpoint not found")

    # Serve known static files from dist root if requested
    static_file = ROOT_STATIC_FILES.get(path)
    if static_file is not None:
        target = os.path.join(dist_dir, static_file)
        if os.path.isfile(target):
            return FileResponse(target)

    return _serve_spa_index()


def run(host: str | None = None, port: int | None = None):
    """CLI entry point for running the Lavender server."""
    import uvicorn

    from server.core.config import HOST, PORT

    resolved_host = HOST if host is None else host
    resolved_port = PORT if port is None else port
    uvicorn.run("server.main:app", host=resolved_host, port=resolved_port, reload=False)
