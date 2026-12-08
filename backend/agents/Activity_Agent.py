import os
import sys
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


class ActivityRecommendation(BaseModel):
    name: str = Field(description="Name of a real activity or experience")
    category: str = Field(description="Activity category such as culture, nature, food, or adventure")
    area: str = Field(description="Neighborhood or nearby area")
    description: str = Field(description="Short description of the activity")
    estimated_duration: str = Field(description="Typical time needed for the activity")
    estimated_cost: float = Field(default=0.0, description="Estimated cost per person, or zero if free")


class ActivityResearch(BaseModel):
    activities: List[ActivityRecommendation] = Field(
        description="A varied list of real activities and experiences"
    )


def _number(value: Any, default: float = 0.0) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = "".join(
            character for character in value if character.isdigit() or character in ".-"
        )
        try:
            return float(cleaned)
        except ValueError:
            pass
    return default


def recommend_activities(
    places: Iterable[Dict[str, Any]],
    interests: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    interest_list = [str(item).strip() for item in (interests or []) if str(item).strip()]
    place_list = [place.copy() for place in places]

    if not interest_list:
        return place_list

    interest_text = " ".join(interest.lower() for interest in interest_list)
    ranked = []
    for place in place_list:
        searchable = " ".join(
            str(place.get(key, "")).lower()
            for key in ("name", "category", "area", "description")
        )
        score = sum(1 for interest in interest_list if interest.lower() in searchable)
        place["_recommendation_score"] = float(score)
        ranked.append(place)

    return sorted(ranked, key=lambda place: place["_recommendation_score"], reverse=True)


def find_local_food(destination: str) -> List[Dict[str, Any]]:
    return _find_activities(destination, "local food experiences, markets, and cooking classes")


def find_adventure_activities(destination: str) -> List[Dict[str, Any]]:
    return _find_activities(destination, "adventure activities and outdoor experiences")


def _find_activities(destination: str, activity_focus: str) -> List[Dict[str, Any]]:
    destination = destination.strip()
    if not destination:
        raise ValueError("A destination is required to find activities.")

    load_dotenv(backend_dir / ".env")
    load_dotenv(backend_dir.parent / ".env")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY must be configured to find activities.")

    model = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        api_key=api_key,
        temperature=0,
    ).with_structured_output(ActivityResearch)
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Recommend 6 to 10 distinct, real activities in or near the requested "
                "destination. Focus on: {activity_focus}. Include practical cost estimates "
                "per person and typical durations. Do not invent exact addresses, booking "
                "availability, opening hours, or promotional prices.",
            ),
            (
                "human",
                "Destination: {destination}",
            ),
        ]
    )
    result: ActivityResearch = (prompt | model).invoke(
        {"destination": destination, "activity_focus": activity_focus}
    )
    return [activity.model_dump() for activity in result.activities]


def rank_activities(
    activities: Iterable[Dict[str, Any]],
    preferences: Optional[Any],
) -> List[Dict[str, Any]]:
    if isinstance(preferences, list):
        preference_items = [str(item).strip().lower() for item in preferences]
        preferences = {"interests": preference_items}
    elif preferences is None:
        preferences = {}
    elif hasattr(preferences, "items"):
        preferences = {str(key).lower(): value for key, value in preferences.items()}
    else:
        preferences = {}

    interests = preferences.get("interests") or preferences.get("preferences") or []
    if isinstance(interests, str):
        interest_list = [interest.strip().lower() for interest in interests.split(",")]
    else:
        interest_list = [str(interest).strip().lower() for interest in interests]
    interest_list = [interest for interest in interest_list if interest]

    max_cost = _number(preferences.get("budget") or preferences.get("max_cost"))

    ranked = []
    for activity in activities:
        activity_copy = activity.copy()
        searchable = " ".join(
            str(activity_copy.get(key, "")).lower()
            for key in ("name", "category", "area", "description")
        )
        score = sum(1.5 for interest in interest_list if interest in searchable)

        cost = _number(activity_copy.get("estimated_cost"))
        if max_cost > 0:
            if cost > max_cost:
                continue
            score += max(0.0, 1.0 - (cost / max_cost))

        activity_copy["_recommendation_score"] = round(score, 2)
        ranked.append(activity_copy)

    return sorted(
        ranked,
        key=lambda activity: activity["_recommendation_score"],
        reverse=True,
    )


def activity_agent(state: TravelState) -> TravelState:
    destination = state.get("destination", "").strip()
    if not destination:
        raise ValueError("A destination is required to find activities.")

    interests = state.get("interests", []) or []
    places = state.get("destination_data", []) or []
    activities = recommend_activities(places, interests)

    normalized_interests = {interest.lower() for interest in interests}
    if "local food" in normalized_interests or "food" in normalized_interests:
        activities.extend(find_local_food(destination))
    if "adventure" in normalized_interests or "outdoor" in normalized_interests:
        activities.extend(find_adventure_activities(destination))

    if not activities:
        activities = _find_activities(destination, "sights, culture, nature, food, and entertainment")

    preferences: Dict[str, Any] = {"interests": interests}
    if state.get("budget"):
        preferences["budget"] = _number(state["budget"]) / max(
            1, int(state.get("travelers", 1) or 1)
        )

    ranked = rank_activities(activities, preferences)
    return {"activities": ranked}


if __name__ == "__main__":
    test_state: TravelState = {
        "destination": "Manali",
        "travelers": 2,
        "budget": 40000,
        "interests": ["adventure", "local food"],
        "destination_data": [],
    }
    data = activity_agent(test_state)
    print(data)
