"""FastAPI web application for video2robot pipeline."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from dotenv import load_dotenv

load_dotenv()

from .auth import is_authenticated
from .routers import auth, files, pipeline, projects, queue, viser

# Paths
WEB_DIR = Path(__file__).parent
TEMPLATES_DIR = WEB_DIR / "templates"
STATIC_DIR = WEB_DIR / "static"

# App
app = FastAPI(
    title="video2robot",
    description="Video → Human Pose → Robot Motion Pipeline",
    version="1.0.0",
)

# Static files & templates
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Routers
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(projects.router, prefix="/api/projects", tags=["projects"])
app.include_router(pipeline.router, prefix="/api/pipeline", tags=["pipeline"])
app.include_router(files.router, prefix="/api/files", tags=["files"])
app.include_router(viser.router, prefix="/api/viser", tags=["viser"])
app.include_router(queue.router, prefix="/api/queue", tags=["queue"])


PUBLIC_PATH_PREFIXES = ("/static", "/health", "/api/auth/login")
PUBLIC_PATHS = {"/login", "/favicon.ico"}


@app.middleware("http")
async def require_shared_password(request: Request, call_next):
    """Protect the intranet workstation with one shared password."""
    path = request.url.path
    is_public = path in PUBLIC_PATHS or any(path.startswith(prefix) for prefix in PUBLIC_PATH_PREFIXES)
    if is_public or is_authenticated(request):
        return await call_next(request)

    if path.startswith("/api/"):
        return JSONResponse({"detail": "Authentication required"}, status_code=401)
    return RedirectResponse(url="/login", status_code=303)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Main page."""
    # Starlette>=1.0 expects request as the first positional argument.
    return templates.TemplateResponse(request, "index.html", {})


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Shared-password login page."""
    if is_authenticated(request):
        return RedirectResponse(url="/", status_code=303)
    return templates.TemplateResponse(request, "login.html", {})


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok"}
