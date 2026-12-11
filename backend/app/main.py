import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.health import router as health_router
from app.api.routes.attempts import router as attempts_router
from app.api.routes.auth import router as auth_router
from app.api.routes.ocr_jobs import router as ocr_jobs_router
from app.api.routes.papers import router as papers_router
from app.api.routes.profile import router as profile_router
from app.config import get_settings

settings = get_settings()

app = FastAPI(title=settings.app_name, version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def _resume_cut_off_uploads():
    import asyncio
    from app.services.assets import resume_unfinished
    app.state.resume_task = asyncio.create_task(resume_unfinished())


# Routers
app.include_router(health_router)
app.include_router(auth_router, prefix="/api/auth")
app.include_router(papers_router, prefix="/api/papers")
app.include_router(profile_router, prefix="/api/profile")
app.include_router(attempts_router, prefix="/api/attempts")
app.include_router(ocr_jobs_router, prefix="/api/ocr/jobs")

from app.api.routes.battles import router as battles_router
app.include_router(battles_router, prefix='/api/battles')

# Uploaded documents and question crops are private, served only by owner-checked routes.

# The separate repair preview serves the built UI and API on one free service.
frontend_dir = os.getenv("FRONTEND_DIST", "")
if frontend_dir and os.path.isdir(frontend_dir):
    from fastapi import HTTPException
    from fastapi.responses import FileResponse
    from pathlib import Path
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dir, "assets")), name="ui-assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def frontend(path: str):
        if path.startswith(("api/", "uploads/")):
            raise HTTPException(status_code=404, detail="Not found")
        return FileResponse(Path(frontend_dir) / "index.html", headers={"Cache-Control": "no-cache"})
