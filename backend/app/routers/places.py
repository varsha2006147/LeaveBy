from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import or_, select

from app.deps import CurrentUser, DbSession
from app.models import Place, Routine
from app.schemas import PlaceCreate, PlaceOut, PlaceUpdate

router = APIRouter(prefix="/places", tags=["places"])


def get_owned_place(db, user, place_id: int) -> Place:
    """Fetch a place AND check ownership in one query.
    Returning 404 (not 403) for someone else's place avoids revealing that it exists.
    Skipping this check is the IDOR bug: guess an id, read someone else's data."""
    place = db.scalar(select(Place).where(Place.id == place_id, Place.user_id == user.id))
    if place is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Place not found")
    return place


@router.post("", response_model=PlaceOut, status_code=status.HTTP_201_CREATED)
def create_place(body: PlaceCreate, user: CurrentUser, db: DbSession):
    place = Place(user_id=user.id, **body.model_dump())
    db.add(place)
    db.commit()
    db.refresh(place)
    return place


@router.get("", response_model=list[PlaceOut])
def list_places(user: CurrentUser, db: DbSession):
    return db.scalars(select(Place).where(Place.user_id == user.id).order_by(Place.id)).all()


@router.get("/{place_id}", response_model=PlaceOut)
def get_place(place_id: int, user: CurrentUser, db: DbSession):
    return get_owned_place(db, user, place_id)


@router.patch("/{place_id}", response_model=PlaceOut)
def update_place(place_id: int, body: PlaceUpdate, user: CurrentUser, db: DbSession):
    place = get_owned_place(db, user, place_id)
    # exclude_unset: only fields the client actually sent. That's what makes PATCH partial.
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(place, field, value)
    db.commit()
    db.refresh(place)
    return place


@router.delete("/{place_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_place(place_id: int, user: CurrentUser, db: DbSession):
    place = get_owned_place(db, user, place_id)
    in_use = db.scalar(
        select(Routine.id).where(
            or_(Routine.origin_place_id == place.id, Routine.destination_place_id == place.id)
        )
    )
    if in_use:
        raise HTTPException(status.HTTP_409_CONFLICT, "Place is used by a routine; delete or change the routine first")
    db.delete(place)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
