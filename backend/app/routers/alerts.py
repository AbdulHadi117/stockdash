from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.limiter import limiter
from app.models import Symbol, User
from app.models.alert import Alert, AlertEvent
from app.schemas.alert import AlertCreate, AlertEventOut, AlertOut, AlertPatch

MAX_ALERTS = 50
router = APIRouter(prefix="/alerts", tags=["alerts"])


def _own(db: Session, user_id: int, alert_id: int) -> Alert:
    a = db.scalar(select(Alert).where(Alert.id == alert_id, Alert.user_id == user_id))
    if a is None:
        raise HTTPException(status_code=404, detail="Not found")
    return a


@router.get("/events", response_model=list[AlertEventOut])
@limiter.limit("60/minute")
def list_events(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return db.scalars(
        select(AlertEvent)
        .join(Alert, Alert.id == AlertEvent.alert_id)
        .where(Alert.user_id == user.id)
        .order_by(AlertEvent.triggered_at.desc(), AlertEvent.id.desc())
        .limit(100)
    ).unique().all()


@router.get("", response_model=list[AlertOut])
@limiter.limit("60/minute")
def list_alerts(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return db.scalars(
        select(Alert).where(Alert.user_id == user.id).order_by(Alert.id.desc())
    ).unique().all()


@router.post("", response_model=AlertOut, status_code=201)
@limiter.limit("30/minute")
def create_alert(
    request: Request,
    body: AlertCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    sym = db.scalar(select(Symbol).where(Symbol.ticker == body.ticker.upper()))
    if sym is None:
        raise HTTPException(status_code=404, detail="Unknown symbol")
    n = db.scalar(select(func.count()).select_from(Alert).where(Alert.user_id == user.id))
    if n >= MAX_ALERTS:
        raise HTTPException(status_code=409, detail=f"Limit of {MAX_ALERTS} alerts")
    a = Alert(
        user_id=user.id, symbol_id=sym.id,
        condition=body.condition, threshold=body.threshold, status="active",
    )
    db.add(a)
    db.commit()
    db.refresh(a)
    return a


@router.patch("/{alert_id}", response_model=AlertOut)
@limiter.limit("60/minute")
def patch_alert(
    request: Request,
    alert_id: int,
    body: AlertPatch,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    a = _own(db, user.id, alert_id)
    a.status = body.status
    db.commit()
    db.refresh(a)
    return a


@router.delete("/{alert_id}", status_code=204)
@limiter.limit("30/minute")
def delete_alert(
    request: Request,
    alert_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.delete(_own(db, user.id, alert_id))
    db.commit()