import os
import sys
from pathlib import Path
from typing import Dict, List, Optional

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field

backend_dir = Path(__file__).resolve().parents[1]
if str(backend_dir) not in sys.path:
    sys.path.append(str(backend_dir))
from state import TravelState


class PlaceRecommendation(BaseModel):
    name: str = Field(description="Name of the real place to visit")
    category: str = Field(
        description="Type of place, such as nature, culture, food, or adventure"
    )
    area: str = Field(
        description="Neighborhood, locality, or nearby area within the destination"
    )
    description: str = Field(description="Why this place is worth visiting")
    estimated_visit_duration: str = Field(
        description="Typical time a visitor may want to spend at this place"
    )


class DestinationResearch(BaseModel):
    places: List[PlaceRecommendation] = Field(
        description="Multiple distinct places to visit in the requested destination"
    )


def destination_agent(state: TravelState) -> TravelState:
    destination = state.get("destination", "").strip()
    if not destination:
        raise ValueError("A destination is required to find places to visit.")

    places = find_tourist_attractions(destination, state.get("interests", []))
    return {"destination_data": places}

def find_tourist_attractions(
    destination: str, interests: Optional[List[str]] = None
) -> List[Dict[str, str]]:
    destination = destination.strip()
    if not destination:
        raise ValueError("A destination is required to find tourist attractions.")

    backend_dir = Path(__file__).resolve().parents[1]
    load_dotenv(backend_dir / ".env")
    load_dotenv(backend_dir.parent / ".env")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY must be configured to find places.")

    model = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        api_key=api_key,
        temperature=0,
    ).with_structured_output(DestinationResearch)
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Recommend 8 to 12 distinct, real places for a visitor to explore. "
                "Keep every recommendation in the requested destination or clearly "
                "identify it as a nearby area. Include a useful mix of well-known "
                "attractions and less-crowded local spots, prioritizing the visitor's "
                "interests when provided. Use the area field to help group places "
                "that could fit into the same outing. Do not invent exact addresses, "
                "opening hours, distances, or travel times.",
            ),
            (
                "human",
                "Destination: {destination}\nInterests: {interests}",
            ),
        ]
    )
    result: DestinationResearch = (prompt | model).invoke(
        {
            "destination": destination,
            "interests": ", ".join(interests or []) or "No specific interests",
        }
    )
    return [place.model_dump() for place in result.places]



data = destination_agent(TravelState(destination="Manali", interests=["adventure", "local food"]))
print(data)  # This will print the structured data returned by the destination_agent function
