from pydantic import BaseModel, ConfigDict, Field

TICKER = r"^[\^A-Za-z0-9.\-]{1,12}$"


class WatchlistCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=50)


class ItemAdd(BaseModel):
    ticker: str = Field(pattern=TICKER)


class WatchlistOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    tickers: list[str]