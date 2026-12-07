
import os
from pathlib import Path
from typing import List, Optional
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from state import TravelState

# # Load environment variables from .env file in backend or parent folder
# current_dir = Path(__file__).resolve().parent
# load_dotenv(current_dir / ".env")
# load_dotenv(current_dir.parent / ".env")

# api_key = os.getenv("GEMINI_API_KEY")

# # 1. Define the exact output structure
# class TripDetails(BaseModel):
#     destination: Optional[str] = Field(default=None, description="Travel destination")
#     days: Optional[int] = Field(default=None, description="Number of days")
#     travellers: Optional[str] = Field(default=None, description="Number or type of travellers (e.g., 'family', '4')")
#     budget: Optional[str] = Field(default=None, description="Trip budget if mentioned, else null")
#     interests: List[str] = Field(default_factory=list, description="List of travel interests")

# # 2. Keep the prompt clean and focused on extraction rules
# prompt = ChatPromptTemplate.from_messages([
#     ("system", "Extract travel details from the user's text. Leave fields null or empty if not mentioned."),
#     ("human", "{text}")
# ])

# # 3. Bind the schema to the model
# llm = ChatGoogleGenerativeAI(model="gemini-3.8-flash", api_key=api_key)
# structured_llm = llm.with_structured_output(TripDetails)

# chain = prompt | structured_llm

# text = input("Enter a string: ")
# result = chain.invoke({"text": text})

# print(result.model_dump_json(indent=2))
# print("Destination:", result.destination)

# #  i want to go manali for 4 days with family i like adventure and local food. my budget is 40000


# main.py
import os
from pathlib import Path
from typing import List, Optional
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, START, END

# Import TravelState from state.py
from state import TravelState

current_dir = Path(__file__).resolve().parent
load_dotenv(current_dir / ".env")
load_dotenv(current_dir.parent / ".env")

api_key = os.getenv("GEMINI_API_KEY")

# Match field names and types with TravelState
class ExtractedTrip(BaseModel):
    source: Optional[str] = Field(default=None, description="Starting city or location")
    destination: Optional[str] = Field(default=None, description="Travel destination")
    start_date: Optional[str] = Field(default=None, description="Start date if mentioned (YYYY-MM-DD)")
    end_date: Optional[str] = Field(default=None, description="End date if mentioned (YYYY-MM-DD)")
    travelers: Optional[int] = Field(default=None, description="Number of travelers as an integer")
    budget: Optional[float] = Field(default=None, description="Total budget as a number")
    interests: List[str] = Field(default_factory=list, description="List of travel interests")

llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite", api_key=api_key, temperature=0)
structured_llm = llm.with_structured_output(ExtractedTrip)

prompt = ChatPromptTemplate.from_messages([
    ("system", "Extract travel details from the user's request. Leave fields null if not provided."),
    ("human", "{user_request}")
])

extractor_chain = prompt | structured_llm

# Node function that reads and updates TravelState
def extract_request_node(state: TravelState) -> TravelState:
    try:
        extracted: ExtractedTrip = extractor_chain.invoke({"user_request": state["user_request"]})
        # Returns only non-None fields to merge into TravelState
        return extracted.model_dump(exclude_none=True)
    except Exception as e:
        return {"errors": state.get("errors", []) + [f"Extraction error: {str(e)}"]}

# Build and run the graph using TravelState
builder = StateGraph(TravelState)
builder.add_node("extractor", extract_request_node)
builder.add_edge(START, "extractor")
builder.add_edge("extractor", END)

graph = builder.compile()

if __name__ == "__main__":
    user_input = input("Enter a string: ")
    initial_state: TravelState = {"user_request": user_input, "errors": []}
    final_state = graph.invoke(initial_state)

    print("Updated State:", final_state)
    print("Destination:", final_state.get("destination"))
