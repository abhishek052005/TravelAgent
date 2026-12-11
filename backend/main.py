import asyncio
import logging
import sys
from datetime import date
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

backend_dir = Path(__file__).resolve().parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from graph import travel_graph

logger = logging.getLogger(__name__)
frontend_dir = backend_dir.parent / "frontend"


class TripRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    source: Optional[str] = Field(default=None, max_length=120)
    destination: str = Field(min_length=2, max_length=120)
    start_date: date
    end_date: date
    travelers: int = Field(default=2, ge=1, le=30)
    budget: Optional[float] = Field(default=None, ge=0)
    interests: list[str] = Field(default_factory=list, max_length=8)

    @field_validator("interests")
    @classmethod
    def clean_interests(cls, interests: list[str]) -> list[str]:
        return [interest.strip() for interest in interests if interest.strip()]

    @model_validator(mode="after")
    def validate_trip_dates(self) -> "TripRequest":
        if self.end_date < self.start_date:
            raise ValueError("Return date must be on or after departure.")
        return self


app = FastAPI(
    title="Travelbrain API",
    description="Personalized trip planning powered by Travelbrain.",
    version="1.0.0",
    telemetry={"logs": False},
)


@app.get("/api/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "travelbrain"}


@app.post("/api/trips")
async def create_trip(request: TripRequest) -> dict:
    trip_state = request.model_dump(mode="json", exclude_none=True)
    if not trip_state.get("budget"):
        trip_state.pop("budget", None)

    try:
        return await asyncio.to_thread(travel_graph.invoke, trip_state)
    except Exception as exc:
        logger.exception("Trip generation failed")
        raise HTTPException(
            status_code=502,
            detail="We couldn't generate this trip right now. Please try again.",
        ) from exc


app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
