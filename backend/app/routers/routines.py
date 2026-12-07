from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.deps import CurrentUser, DbSession
from app.models import Routine
from app.routers.places import get_owned_place
from app.schemas import RoutineCreate, RoutineOut, RoutineUpdate, days_to_mask

router = APIRouter(prefix="/routines", tags=["routines"])


def get_owned_routine(db, user, routine_id: int) -> Routine:
    routine = db.scalar(select(Routine).where(Routine.id == routine_id, Routine.user_id == user.id))
    if routine is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Routine not found")
    return routine


def check_places(db, user, origin_id: int, destination_id: int) -> None:
    if origin_id == destination_id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Origin and destination must differ")
    # Both places must belong to this user, or a user could build a routine
    # around someone else's saved home address.
    get_owned_place(db, user, origin_id)
    get_owned_place(db, user, destination_id)


@router.post("", response_model=RoutineOut, status_code=status.HTTP_201_CREATED)
def create_routine(body: RoutineCreate, user: CurrentUser, db: DbSession):
    check_places(db, user, body.origin_place_id, body.destination_place_id)
    routine = Routine(
        user_id=user.id,
        name=body.name,
        origin_place_id=body.origin_place_id,
        destination_place_id=body.destination_place_id,
        departure_time=body.departure_time,
        days_mask=days_to_mask(body.days),
    )
    db.add(routine)
    db.commit()
    db.refresh(routine)
    return RoutineOut.from_model(routine)


@router.get("", response_model=list[RoutineOut])
def list_routines(user: CurrentUser, db: DbSession):
    rows = db.scalars(select(Routine).where(Routine.user_id == user.id).order_by(Routine.id)).all()
    return [RoutineOut.from_model(r) for r in rows]


@router.get("/{routine_id}", response_model=RoutineOut)
def get_routine(routine_id: int, user: CurrentUser, db: DbSession):
    return RoutineOut.from_model(get_owned_routine(db, user, routine_id))


@router.patch("/{routine_id}", response_model=RoutineOut)
def update_routine(routine_id: int, body: RoutineUpdate, user: CurrentUser, db: DbSession):
    routine = get_owned_routine(db, user, routine_id)
    changes = body.model_dump(exclude_unset=True)

    if "origin_place_id" in changes or "destination_place_id" in changes:
        check_places(
            db,
            user,
            changes.get("origin_place_id", routine.origin_place_id),
            changes.get("destination_place_id", routine.destination_place_id),
        )
    if "days" in changes:
        routine.days_mask = days_to_mask(changes.pop("days"))
    for field, value in changes.items():
        setattr(routine, field, value)

    db.commit()
    db.refresh(routine)
    return RoutineOut.from_model(routine)


@router.delete("/{routine_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_routine(routine_id: int, user: CurrentUser, db: DbSession):
    db.delete(get_owned_routine(db, user, routine_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
