from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.limiter import limiter
from app.models import Symbol, User
from app.models.watchlist import Watchlist, WatchlistItem
from app.schemas.watchlist import ItemAdd, WatchlistCreate, WatchlistOut

MAX_LISTS = 10
MAX_ITEMS = 50
router = APIRouter(prefix="/watchlists", tags=["watchlists"])


def _own(db: Session, user_id: int, wl_id: int) -> Watchlist:
    wl = db.scalar(
        select(Watchlist).where(Watchlist.id == wl_id, Watchlist.user_id == user_id)
    )
    if wl is None:
        raise HTTPException(status_code=404, detail="Not found")
    return wl


@router.get("", response_model=list[WatchlistOut])
@limiter.limit("60/minute")
def list_watchlists(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return db.scalars(
        select(Watchlist)
        .where(Watchlist.user_id == user.id)
        .order_by(Watchlist.created_at, Watchlist.id)
    ).all()


@router.post("", response_model=WatchlistOut, status_code=201)
@limiter.limit("30/minute")
def create_watchlist(
    request: Request,
    body: WatchlistCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    n = db.scalar(
        select(func.count()).select_from(Watchlist).where(Watchlist.user_id == user.id)
    )
    if n >= MAX_LISTS:
        raise HTTPException(status_code=409, detail=f"Limit of {MAX_LISTS} watchlists")
    wl = Watchlist(user_id=user.id, name=body.name)
    db.add(wl)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Watchlist name already exists")
    db.refresh(wl)
    return wl


@router.delete("/{wl_id}", status_code=204)
@limiter.limit("30/minute")
def delete_watchlist(
    request: Request,
    wl_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.delete(_own(db, user.id, wl_id))
    db.commit()


@router.post("/{wl_id}/items", response_model=WatchlistOut, status_code=201)
@limiter.limit("60/minute")
def add_item(
    request: Request,
    wl_id: int,
    body: ItemAdd,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    wl = _own(db, user.id, wl_id)
    sym = db.scalar(select(Symbol).where(Symbol.ticker == body.ticker.upper()))
    if sym is None:
        raise HTTPException(status_code=404, detail="Unknown symbol")
    if len(wl.items) >= MAX_ITEMS:
        raise HTTPException(status_code=409, detail=f"Limit of {MAX_ITEMS} symbols")
    if any(i.symbol_id == sym.id for i in wl.items):
        raise HTTPException(status_code=409, detail="Already in watchlist")
    wl.items.append(WatchlistItem(symbol_id=sym.id))
    db.commit()
    db.refresh(wl)
    return wl


@router.delete("/{wl_id}/items/{ticker}", status_code=204)
@limiter.limit("60/minute")
def remove_item(
    request: Request,
    wl_id: int,
    ticker: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    wl = _own(db, user.id, wl_id)
    item = next((i for i in wl.items if i.symbol.ticker == ticker.upper()), None)
    if item is None:
        raise HTTPException(status_code=404, detail="Not found")
    wl.items.remove(item)
    db.commit()