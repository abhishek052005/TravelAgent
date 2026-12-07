import streamlit as st

from state import TravelState

st.set_page_config(page_title="AI Travel Planner", page_icon="✈️")
st.title("✈️ Travel Planner")
st.write("Enter your trip details below to update your travel plan.")

if "travel_state" not in st.session_state:
    st.session_state.travel_state: TravelState = {"errors": []}

travel_state = st.session_state.travel_state

with st.form("trip_details_form"):
    source = st.text_input("Starting location", value=travel_state.get("source", ""))
    destination = st.text_input("Destination", value=travel_state.get("destination", ""))
    start_date = st.text_input(
        "Start date (YYYY-MM-DD)", value=travel_state.get("start_date", "")
    )
    end_date = st.text_input(
        "End date (YYYY-MM-DD)", value=travel_state.get("end_date", "")
    )
    travelers = st.number_input(
        "Number of travelers",
        min_value=1,
        step=1,
        value=max(1, travel_state.get("travelers", 1)),
    )
    budget = st.number_input(
        "Budget",
        min_value=0.0,
        step=1000.0,
        value=max(0.0, travel_state.get("budget", 0.0)),
        help="Enter 0 if you do not have a set budget.",
    )
    interests = st.text_input(
        "Interests (comma-separated)",
        value=", ".join(travel_state.get("interests", [])),
        placeholder="Adventure, local food, sightseeing",
    )
    submitted = st.form_submit_button("Save trip details")

if submitted:
    updated_state = travel_state.copy()

    optional_fields = {
        "source": source.strip(),
        "destination": destination.strip(),
        "start_date": start_date.strip(),
        "end_date": end_date.strip(),
    }
    for field, value in optional_fields.items():
        if value:
            updated_state[field] = value
        else:
            updated_state.pop(field, None)

    updated_state["travelers"] = travelers
    if budget > 0:
        updated_state["budget"] = budget
    else:
        updated_state.pop("budget", None)
    updated_state["interests"] = [
        interest.strip() for interest in interests.split(",") if interest.strip()
    ]

    st.session_state.travel_state = updated_state
    st.success("Trip details saved.")

st.subheader("Current TravelState")
st.json(st.session_state.travel_state)
