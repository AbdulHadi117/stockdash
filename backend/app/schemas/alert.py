import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TICKER = r"^[\^A-Za-z0-9.\-]{1,12}$"


class AlertCreate(BaseModel):
    ticker: str = Field(pattern=TICKER)
    condition: Literal["above", "below"]
    threshold: float = Field(gt=0, lt=1e9, allow_inf_nan=False)


class AlertPatch(BaseModel):
    status: Literal["active", "disabled"]


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    ticker: str
    condition: str
    threshold: float
    status: str
    created_at: dt.datetime


class AlertEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    alert_id: int
    ticker: str
    condition: str
    threshold: float
    triggered_at: dt.datetime
    price_at_trigger: float
    price_date: dt.date