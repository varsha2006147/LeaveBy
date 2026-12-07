"""App entry point. uvicorn runs `app.main:app`."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import settings
from app.deps import DbSession
from app.routers import bookings, places, places_search, quotes, reminders, routines, users

app = FastAPI(title=settings.app_name)

# The web app runs on a different origin (localhost:5173), so the browser needs CORS permission.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users.router)
app.include_router(places_search.router)  # before places: "/places/search" must not match "/places/{place_id}"
app.include_router(places.router)
app.include_router(routines.router)
app.include_router(quotes.router)
app.include_router(bookings.router)
app.include_router(reminders.router)


@app.get("/health", tags=["meta"])
def health(db: DbSession):
    """Liveness + DB check. Docker and uptime monitors call this."""
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
