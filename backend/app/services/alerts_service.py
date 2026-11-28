from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Price
from app.models.alert import Alert, AlertEvent


def is_triggered(condition: str, threshold: float, price: float) -> bool:
    if condition == "above":
        return price >= threshold
    if condition == "below":
        return price <= threshold
    return False


def evaluate_alerts(db: Session) -> int:
    """Compare active alerts to the latest stored close. Returns number fired."""
    alerts = db.scalars(select(Alert).where(Alert.status == "active")).all()
    if not alerts:
        return 0
    ids = {a.symbol_id for a in alerts}
    latest = {
        sid: (d, c)
        for sid, d, c in db.execute(
            select(Price.symbol_id, Price.date, Price.close)
            .where(Price.symbol_id.in_(ids), Price.close.is_not(None))
            .distinct(Price.symbol_id)
            .order_by(Price.symbol_id, Price.date.desc())
        )
    }
    fired = 0
    for a in alerts:
        row = latest.get(a.symbol_id)
        if row is None or not is_triggered(a.condition, a.threshold, row[1]):
            continue
        res = db.execute(
            update(Alert)
            .where(Alert.id == a.id, Alert.status == "active")
            .values(status="triggered")
        )
        if res.rowcount == 1:
            db.add(AlertEvent(alert_id=a.id, price_at_trigger=row[1], price_date=row[0]))
            fired += 1
    db.commit()
    return fired