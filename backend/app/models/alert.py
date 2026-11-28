import datetime as dt

from sqlalchemy import (
    CheckConstraint, Date, DateTime, Float, ForeignKey, Integer, String, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint("condition IN ('above','below')", name="ck_alert_condition"),
        CheckConstraint(
            "status IN ('active','triggered','disabled')", name="ck_alert_status"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    symbol_id: Mapped[int] = mapped_column(ForeignKey("symbols.id", ondelete="CASCADE"))
    condition: Mapped[str] = mapped_column(String(5))
    threshold: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(
        String(10), default="active", server_default="active"
    )
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    symbol = relationship("Symbol", lazy="joined")

    @property
    def ticker(self) -> str:
        return self.symbol.ticker


class AlertEvent(Base):
    __tablename__ = "alert_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    alert_id: Mapped[int] = mapped_column(
        ForeignKey("alerts.id", ondelete="CASCADE"), index=True
    )
    triggered_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    price_at_trigger: Mapped[float] = mapped_column(Float)
    price_date: Mapped[dt.date] = mapped_column(Date)

    alert = relationship("Alert", lazy="joined")

    @property
    def ticker(self) -> str:
        return self.alert.ticker

    @property
    def condition(self) -> str:
        return self.alert.condition

    @property
    def threshold(self) -> float:
        return self.alert.threshold