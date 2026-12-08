import os
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field

backend_dir = Path(__file__).resolve().parents[1]
if str(backend_dir) not in sys.path:
    sys.path.append(str(backend_dir))
from state import TravelState


class HotelRecommendation(BaseModel):
    name: str = Field(description="Name of a real hotel or hostel")
    accommodation_type: str = Field(description="hotel, hostel, resort, guesthouse, or similar")
    area: str = Field(description="Neighborhood or area near the destination")
    price_per_night: float = Field(description="Estimated price per room per night")
    rating: float = Field(description="Estimated guest rating from 0 to 5")
    description: str = Field(description="Short summary of suitability and location")
    amenities: List[str] = Field(default_factory=list)


class AccommodationResearch(BaseModel):
    accommodations: List[HotelRecommendation] = Field(
        description="A varied list of hotels and hostels"
    )


def _number(value: Any, default: float = 0.0) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = "".join(character for character in value if character.isdigit() or character in ".-")
        try:
            return float(cleaned)
        except ValueError:
            pass
    return default


def _hotel_price(hotel: Dict[str, Any]) -> float:
    for key in ("price_per_night", "price", "nightly_price", "cost_per_night"):
        if key in hotel:
            return _number(hotel[key])
    return 0.0


def _hotel_rating(hotel: Dict[str, Any]) -> float:
    for key in ("rating", "guest_rating", "score"):
        if key in hotel:
            return _number(hotel[key])
    return 0.0


def calculate_stay_cost(price: float, nights: int, rooms: int = 1) -> float:
    price_value = _number(price)
    nights_value = max(0, int(nights))
    rooms_value = max(1, int(rooms))
    return round(price_value * nights_value * rooms_value, 2)


def search_hotels(destination: str) -> List[Dict[str, Any]]:
    destination = destination.strip()
    if not destination:
        raise ValueError("A destination is required to find accommodations.")

    load_dotenv(backend_dir / ".env")
    load_dotenv(backend_dir.parent / ".env")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY must be configured to find accommodations.")

    model = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        api_key=api_key,
        temperature=0,
    ).with_structured_output(AccommodationResearch)
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Find 8 to 12 varied, real hotels or hostels in or near the requested "
                "destination. Include a practical mix of budget, mid-range, and premium "
                "options. Use realistic local-currency price estimates per room per night "
                "and ratings out of 5. Prefer properties that are verifiable, but do not "
                "invent exact availability or promotions.",
            ),
            (
                "human",
                "Destination: {destination}",
            ),
        ]
    )
    result: AccommodationResearch = (prompt | model).invoke(
        {"destination": destination}
    )
    return [hotel.model_dump() for hotel in result.accommodations]


def filter_hotels_by_budget(
    hotels: Iterable[Dict[str, Any]], budget: float
) -> List[Dict[str, Any]]:
    budget_value = _number(budget)
    if budget_value <= 0:
        return list(hotels)
    return [
        hotel
        for hotel in hotels
        if _hotel_price(hotel) <= budget_value
    ]


def rank_hotels(
    hotels: Iterable[Dict[str, Any]],
    preferences: Optional[Any],
) -> List[Dict[str, Any]]:
    if isinstance(preferences, list):
        preference_items = [str(item).strip().lower() for item in preferences]
        preferences = {"interests": preference_items}
    elif preferences is None:
        preferences = {}
    else:
        preferences = {key.lower(): value for key, value in preferences.items()}

    max_budget = _number(
        preferences.get("budget")
        or preferences.get("max_price")
        or preferences.get("max_price_per_night"),
    )
    min_rating = _number(preferences.get("min_rating"), 0.0)
    preferred_area = str(
        preferences.get("location")
        or preferences.get("area")
        or preferences.get("preferred_area")
        or ""
    ).strip().lower()

    interest_values = preferences.get("interests") or preferences.get("amenities") or []
    if isinstance(interest_values, str):
        interest_text = interest_values.lower()
    else:
        interest_text = " ".join(str(item).lower() for item in interest_values)

    ranked: List[Dict[str, Any]] = []
    for hotel in hotels:
        hotel_copy = hotel.copy()
        price = _hotel_price(hotel_copy)
        rating = _hotel_rating(hotel_copy)
        area = str(hotel_copy.get("area", "")).lower()
        description = str(hotel_copy.get("description", "")).lower()
        amenities = " ".join(
            str(amenity).lower()
            for amenity in hotel_copy.get("amenities", [])
            if isinstance(hotel_copy.get("amenities"), list)
        )

        score = rating * 2.0
        if max_budget > 0:
            score += max(0.0, 1.0 - (price / max_budget)) * 2.0
        if preferred_area and preferred_area in area:
            score += 2.0
        if interest_text:
            searchable = f"{area} {description} {amenities}"
            if interest_text in searchable:
                score += 1.5
        if rating >= min_rating:
            score += 0.5

        hotel_copy["_recommendation_score"] = round(score, 2)
        ranked.append(hotel_copy)

    return sorted(
        ranked,
        key=lambda hotel: hotel["_recommendation_score"],
        reverse=True,
    )


def _trip_nights(state: TravelState) -> int:
    try:
        start = date.fromisoformat(state.get("start_date", ""))
        end = date.fromisoformat(state.get("end_date", ""))
        return max(1, (end - start).days)
    except (TypeError, ValueError):
        return 1


def accommodation_agent(state: TravelState) -> TravelState:
    destination = state.get("destination", "").strip()
    if not destination:
        raise ValueError("A destination is required to find accommodations.")

    nights = _trip_nights(state)
    travelers = max(1, int(state.get("travelers", 1) or 1))
    rooms = max(1, (travelers + 1) // 2)

    hotels = search_hotels(destination)
    total_budget = _number(state.get("budget"))

    preferences: Dict[str, Any] = {}
    if state.get("interests"):
        preferences["interests"] = state["interests"]
    if total_budget > 0:
        nightly_budget = total_budget / (nights * rooms)
        preferences["budget"] = nightly_budget
        hotels = filter_hotels_by_budget(hotels, nightly_budget)

    ranked = rank_hotels(hotels, preferences)
    for hotel in ranked:
        hotel["nights"] = nights
        hotel["rooms"] = rooms
        hotel["estimated_total_cost"] = calculate_stay_cost(
            _hotel_price(hotel), nights, rooms
        )

    return {"accommodation_data": ranked}


if __name__ == "__main__":
    test_state: TravelState = {
        "destination": "Mumbai, India",
        "start_date": "2026-12-20",
        "end_date": "2026-12-23",
        "travelers": 2,
        "budget": 18000,
        "interests": ["wifi", "breakfast"],
    }
    data = accommodation_agent(test_state)
    print(data)
