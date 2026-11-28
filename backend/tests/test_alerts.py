import pytest
from pydantic import ValidationError

from app.schemas.alert import AlertCreate
from app.services.alerts_service import is_triggered


@pytest.mark.parametrize(
    "cond,thr,price,expected",
    [
        ("above", 100, 100, True),
        ("above", 100, 99.99, False),
        ("below", 100, 100, True),
        ("below", 100, 100.01, False),
    ],
)
def test_is_triggered(cond, thr, price, expected):
    assert is_triggered(cond, thr, price) is expected


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(ticker="AAPL", condition="equal", threshold=1),
        dict(ticker="AAPL", condition="above", threshold=-1),
        dict(ticker="AAPL", condition="above", threshold=float("nan")),
        dict(ticker="AAPL;DROP", condition="above", threshold=1),
    ],
)
def test_alert_schema_rejects_bad_input(kwargs):
    with pytest.raises(ValidationError):
        AlertCreate(**kwargs)