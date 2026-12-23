from typing import Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel


class LiveStatus(BaseModel):
    status: Literal["live"]


router = APIRouter(prefix="/api/v1")


@router.get("/health/live", tags=["health"])
async def live(response: Response) -> LiveStatus:
    response.headers["Cache-Control"] = "no-store"
    return LiveStatus(status="live")
