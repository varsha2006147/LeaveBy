"""App entry point. uvicorn runs `app.main:app`."""
from fastapi import FastAPI
from sqlalchemy import text

from app.config import settings
from app.deps import DbSession
from app.routers import places, quotes, routines, users

app = FastAPI(title=settings.app_name)

app.include_router(users.router)
app.include_router(places.router)
app.include_router(routines.router)
app.include_router(quotes.router)


@app.get("/health", tags=["meta"])
def health(db: DbSession):
    """Liveness + DB check. Docker and uptime monitors call this."""
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
