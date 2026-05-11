from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, HttpUrl


class HealthResponse(BaseModel):
    status: Literal["ok"]


class DiscoverCredentials(BaseModel):
    email: str
    password: str


class DiscoverRequest(BaseModel):
    url: HttpUrl
    engine: Literal["auto", "playwright"] = "auto"
    credentials: DiscoverCredentials | None = None
    run_tests: bool = False
