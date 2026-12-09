import os
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, Iterable, List

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field

backend_dir = Path(__file__).resolve().parents[1]
if str(backend_dir) not in sys.path:
    sys.path.append(str(backend_dir))
from state import TravelState


class ItineraryStop(BaseModel):
    time: str = Field(description="Start time")
    title: str = Field(description="Activity name")
    area: str = Field(default="", description="Area or neighborhood")
    description: str = Field(default="", description="Short description")
    duration: str = Field(default="1 hour", description="Suggested duration")


class DailyItinerary(BaseModel):
    day: int
    date: str = ""
    title: str = ""
    stops: List[ItineraryStop] = Field(default_factory=list)


class GeneratedItinerary(BaseModel):
    itinerary: List[DailyItinerary]


def group_places_by_location(
    places: Iterable[Dict[str, Any]],
) -> Dict[str, List[Dict[str, Any]]]:
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for place in places:
        if not isinstance(place, dict):
            continue
        area = str(place.get("area") or place.get("location") or "General").strip()
        grouped.setdefault(area or "General", []).append(place)
    return grouped


def assign_time_slots(activities: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    times = ("9:00 AM", "11:00 AM", "1:00 PM", "3:00 PM", "5:30 PM")
    result = []

    for index, activity in enumerate(activities):
        result.append(
            {
                "time": activity.get("time") or times[index % len(times)],
                "title": str(activity.get("title") or activity.get("name") or "").strip(),
                "area": str(activity.get("area") or ""),
                "description": str(activity.get("description") or ""),
                "duration": str(
                    activity.get("duration")
                    or activity.get("estimated_duration")
                    or "1 hour"
                ),
            }
        )

    return [stop for stop in result if stop["title"]]


def validate_daily_schedule(
    itinerary: Iterable[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    validated = []

    for index, day in enumerate(itinerary, start=1):
        if not isinstance(day, dict):
            continue
        stops = day.get("stops") or day.get("activities") or []
        validated.append(
            {
                "day": day.get("day") or index,
                "date": str(day.get("date") or ""),
                "title": str(day.get("title") or f"Day {index}"),
                "stops": assign_time_slots(stops) if isinstance(stops, list) else [],
            }
        )

    return validated


def create_daily_itinerary(
    places: Iterable[Dict[str, Any]],
    days: int,
) -> List[Dict[str, Any]]:
    day_count = max(1, int(days))
    place_list = [place.copy() for place in places if isinstance(place, dict)]

    unique = []
    seen = set()
    for place in place_list:
        name = str(place.get("name") or place.get("title") or "").strip()
        if name and name.lower() not in seen:
            seen.add(name.lower())
            unique.append(place)

    itinerary = []
    for day in range(1, day_count + 1):
        if unique:
            selected = [
                {
                    "name": str(place.get("name") or place.get("title") or ""),
                    "area": str(place.get("area") or place.get("location") or ""),
                    "description": str(place.get("description") or ""),
                    "duration": str(place.get("estimated_duration") or "1 hour"),
                }
                for place in (
                    unique[((day - 1) * 4 + offset) % len(unique)]
                    for offset in range(4)
                )
            ]
        else:
            selected = [
                {
                    "name": "Local exploration",
                    "description": "Explore the destination at a relaxed pace.",
                    "duration": "3 hours",
                }
            ]

        itinerary.append(
            {
                "day": day,
                "title": f"Day {day}",
                "stops": assign_time_slots(selected),
            }
        )

    return validate_daily_schedule(itinerary)


def generate_itinerary(
    state: TravelState,
    places: List[Dict[str, Any]],
    days: int,
) -> List[Dict[str, Any]]:
    backend_dir = Path(__file__).resolve().parents[1]
    load_dotenv(backend_dir / ".env")
    load_dotenv(backend_dir.parent / ".env")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return create_daily_itinerary(places, days)

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Create a realistic day-wise itinerary for {destination}. "
                "Group nearby places, include meal breaks, use practical time "
                "slots, and avoid unrealistic travel.",
            ),
            (
                "human",
                "Days: {days}\n"
                "Start date: {start_date}\n"
                "Travelers: {travelers}\n"
                "Interests: {interests}\n"
                "Places and activities: {places}",
            ),
        ]
    )
    model = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        api_key=api_key,
        temperature=0,
    ).with_structured_output(GeneratedItinerary)

    result = (prompt | model).invoke(
        {
            "destination": state["destination"],
            "days": days,
            "start_date": state.get("start_date") or "Not provided",
            "travelers": state.get("travelers") or 1,
            "interests": ", ".join(state.get("interests", []) or []) or "No preferences",
            "places": places,
        }
    )
    return validate_daily_schedule([day.model_dump() for day in result.itinerary])


def itinerary_agent(state: TravelState) -> TravelState:
    destination = str(state.get("destination") or "").strip()
    if not destination:
        raise ValueError("A destination is required to generate an itinerary.")

    try:
        start = date.fromisoformat(str(state.get("start_date", "")))
        end = date.fromisoformat(str(state.get("end_date", "")))
        days = max(1, (end - start).days + 1)
    except (TypeError, ValueError):
        start = None
        days = 1

    candidates = []
    for key in ("activities", "destination_data"):
        values = state.get(key, []) or []
        candidates.extend(value for value in values if isinstance(value, dict))

    try:
        itinerary = generate_itinerary(state, candidates, days)
    except Exception as exc:
        itinerary = create_daily_itinerary(candidates, days)
        return {
            "itinerary": itinerary,
            "errors": list(state.get("errors", []) or [])
            + [f"Itinerary generation fallback used: {str(exc)}"],
        }

    if start:
        for day in itinerary:
            day_number = max(1, int(day["day"]))
            day["date"] = (start + timedelta(days=day_number - 1)).isoformat()

    return {"itinerary": itinerary}
