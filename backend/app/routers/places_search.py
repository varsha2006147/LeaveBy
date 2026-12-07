"""Place search, proxied through our server.

Why proxy instead of letting the browser call Nominatim (OpenStreetMap search)?
- Nominatim's usage policy asks for an identifying User-Agent, which browsers won't let us set.
- One place to add caching or switch providers later, without touching the app.
"""
from typing import Annotated

import httpx
from fastapi import APIRouter, HTTPException, Query

from app.config import settings
from app.deps import CurrentUser
from app.schemas import PlaceSearchResult

router = APIRouter(tags=["places"])


@router.get("/places/search", response_model=list[PlaceSearchResult])
def search_places(
    user: CurrentUser,
    q: Annotated[str, Query(min_length=2, max_length=120)],
    near_lat: float | None = None,
    near_lng: float | None = None,
):
    params = {"q": q, "format": "jsonv2", "limit": "6", "countrycodes": "in", "addressdetails": "0"}
    if near_lat is not None and near_lng is not None:
        params["viewbox"] = f"{near_lng - 0.4},{near_lat + 0.4},{near_lng + 0.4},{near_lat - 0.4}"
    try:
        r = httpx.get(
            f"{settings.nominatim_url.rstrip('/')}/search",
            params=params,
            headers={"User-Agent": settings.http_user_agent},
            timeout=8,
        )
        r.raise_for_status()
    except httpx.HTTPError:
        raise HTTPException(502, "Place search is unavailable right now. Try again in a minute.")
    out = []
    for item in r.json():
        name, _, rest = item["display_name"].partition(",")
        out.append(PlaceSearchResult(name=name.strip(), address=rest.strip(), lat=item["lat"], lng=item["lon"]))
    return out
