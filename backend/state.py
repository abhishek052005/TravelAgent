from typing import TypedDict, List, Dict, Any


class TravelState(TypedDict, total=False):

    user_request: str

    source: str
    destination: str

    start_date: str
    end_date: str

    travelers: int
    budget: float

    interests: List[str]

    destination_data: List[Dict]
    transport_data: List[Dict]
    accommodation_data: List[Dict]
    activities: List[Dict]

    weather_data: Dict[str, Any]

    budget_breakdown: Dict[str, Any]

    itinerary: List[Dict]

    optimized_routes: List[Dict]

    validation_result: Dict[str, Any]

    errors: List[str]

    final_plan: Dict[str, Any]