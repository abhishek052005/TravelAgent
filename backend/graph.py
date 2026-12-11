from langgraph.graph import StateGraph, START, END

from state import TravelState

from agents.destination_agent import destination_agent
# from agents.budget_agent import budget_agent
from agents.Itinerary_Generation_Agent import itinerary_agent
from agents.Accommodation_Agent import accommodation_agent
from agents.Activity_Agent import activity_agent
# from agents.critic_agent import critic_agent


builder = StateGraph(TravelState)

builder.add_node("destination", destination_agent)
builder.add_node("itinerary", itinerary_agent)
builder.add_node("accommodation", accommodation_agent)
builder.add_node("activity", activity_agent)


builder.add_edge(START, "destination")
builder.add_edge("destination", "accommodation")
builder.add_edge("accommodation", "activity")
builder.add_edge("activity", "itinerary")
builder.add_edge("itinerary", END)

travel_graph = builder.compile()
travel_graph