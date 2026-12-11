import json
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict

import streamlit as st

backend_dir = Path(__file__).resolve().parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from graph import travel_graph
from state import TravelState


st.set_page_config(
    page_title="Travelbrain | AI Trip Planner",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    :root { color-scheme: light; }
    html, body, [data-testid="stApp"], [data-testid="stAppViewContainer"] {
        background: #f5f7fb !important;
        color: #17212f !important;
    }
    .block-container { max-width: 1180px; padding: 2rem 2rem 3rem; }
    [data-testid="stHeader"] { background: rgba(245, 247, 251, .95); }
    [data-testid="stSidebar"] {
        background: #fff !important;
        border-right: 1px solid #e8ebf2;
    }
    [data-testid="stAppViewContainer"] p,
    [data-testid="stAppViewContainer"] label,
    [data-testid="stAppViewContainer"] h1,
    [data-testid="stAppViewContainer"] h2,
    [data-testid="stAppViewContainer"] h3,
    [data-testid="stAppViewContainer"] [data-testid="stWidgetLabel"] p,
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {
        color: #17212f !important;
    }
    [data-testid="stAppViewContainer"] input,
    [data-testid="stSidebar"] input,
    [data-testid="stAppViewContainer"] textarea,
    [data-testid="stSidebar"] textarea,
    [data-testid="stAppViewContainer"] [data-baseweb="select"] > div,
    [data-testid="stSidebar"] [data-baseweb="select"] > div {
        color: #17212f !important;
        background-color: #fff !important;
        border-color: #cbd3df !important;
    }
    [data-testid="stAppViewContainer"] input::placeholder,
    [data-testid="stSidebar"] input::placeholder {
        color: #687386 !important;
        opacity: 1;
    }
    [data-testid="stAppViewContainer"] [data-baseweb="tag"],
    [data-testid="stSidebar"] [data-baseweb="tag"] {
        background: #e7f4f1 !important;
        color: #145c58 !important;
    }
    [data-testid="stAppViewContainer"] [data-testid="stMetric"],
    [data-testid="stAppViewContainer"] [data-testid="stVerticalBlockBorderWrapper"] {
        color: #17212f;
        background: #fff;
        border-color: #e8ebf2;
    }
    .hero {
        padding: 2.2rem 2.4rem; border-radius: 22px; color: white;
        background: linear-gradient(120deg, #123b50 0%, #167d82 58%, #43a58e 100%);
        margin-bottom: 1.5rem;
    }
    .hero h1 { color: #fff !important; margin: 0 0 .4rem; font-size: 2.4rem; }
    .hero p { color: #e2f2ef !important; font-size: 1.05rem; margin: 0; }
    .eyebrow {
        color: #a9ddd1; font-weight: 700; letter-spacing: .12em;
        text-transform: uppercase; font-size: .75rem;
    }
    div[data-testid="stMetric"] {
        background: white; padding: 1rem 1.2rem; border-radius: 14px;
        border: 1px solid #e8ebf2;
    }
    div[data-testid="stMetric"] label,
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {
        color: #17212f !important;
    }
    .stop-time { color: #178078; font-weight: 700; font-size: .9rem; }
    .muted { color: #687386; font-size: .9rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

if "trip_result" not in st.session_state:
    st.session_state.trip_result = None

st.sidebar.markdown("## ✈️ Plan your trip")
st.sidebar.caption("Tell us the basics. Travelbrain will build a complete plan.")

today = date.today()
with st.sidebar.form("trip_form"):
    source = st.text_input("Starting from", placeholder="e.g. Delhi")
    destination = st.text_input("Where to?", placeholder="e.g. Manali")
    departure = st.date_input("Departure", value=today + timedelta(days=14))
    return_date = st.date_input(
        "Return", value=today + timedelta(days=18), min_value=departure
    )
    travelers = st.number_input("Travelers", min_value=1, max_value=30, value=2)
    budget = st.number_input(
        "Total budget (local currency)",
        min_value=0,
        value=40000,
        step=5000,
        help="Set to 0 if you do not have a budget limit.",
    )
    interests = st.multiselect(
        "What are you into?",
        ["Adventure", "Local food", "Nature", "Culture", "Shopping", "Relaxation"],
        default=["Nature"],
    )
    submitted = st.form_submit_button(
        "✨ Generate my trip", type="primary", use_container_width=True
    )

if submitted:
    if not destination.strip():
        st.sidebar.error("Enter a destination to continue.")
    elif return_date < departure:
        st.sidebar.error("Return date must be on or after departure.")
    else:
        trip_state: TravelState = {
            "source": source.strip(),
            "destination": destination.strip(),
            "start_date": departure.isoformat(),
            "end_date": return_date.isoformat(),
            "travelers": int(travelers),
            "interests": interests,
            "errors": [],
        }
        if budget:
            trip_state["budget"] = float(budget)

        st.session_state.trip_result = None
        try:
            with st.spinner("Finding places, stays, activities, and shaping your itinerary..."):
                st.session_state.trip_result = travel_graph.invoke(trip_state)
        except Exception as exc:
            st.error(f"Could not generate the trip: {exc}")

st.markdown(
    """
    <section class="hero">
      <div class="eyebrow">Your next trip, thoughtfully planned</div>
      <h1>Travel more. Plan less.</h1>
      <p>Personalized places, stays, activities, and a day-by-day itinerary — all in one place.</p>
    </section>
    """,
    unsafe_allow_html=True,
)

result: Dict[str, Any] = st.session_state.trip_result or {}
if not result:
    st.subheader("Start with a destination")
    st.write(
        "Choose your dates and travel style in the sidebar, then generate a plan "
        "tailored to your trip."
    )
else:
    for error in result.get("errors", []) or []:
        st.warning(error)

    itinerary = result.get("itinerary", []) or []
    stays = result.get("accommodation_data", []) or []
    activities = result.get("activities", []) or []
    places = result.get("destination_data", []) or []

    trip = result.get("destination", "Your trip")
    st.subheader(f"Your trip to {trip}")
    metric_columns = st.columns(4)
    metric_columns[0].metric("Trip length", f"{len(itinerary)} days")
    metric_columns[1].metric("Travelers", result.get("travelers", "—"))
    metric_columns[2].metric("Places", len(places))
    metric_columns[3].metric("Stay options", len(stays))

    json_data = json.dumps(result, indent=2, ensure_ascii=False, default=str)
    st.download_button(
        "⬇️ Download trip plan",
        data=json_data,
        file_name=f"{str(trip).lower().replace(' ', '-')}-trip-plan.json",
        mime="application/json",
    )

    itinerary_tab, stays_tab, activities_tab, places_tab = st.tabs(
        ["🗓️ Itinerary", "🛏️ Stays", "🌿 Activities", "📍 Places"]
    )

    with itinerary_tab:
        if not itinerary:
            st.info("No itinerary was returned.")
        for day in itinerary:
            day_number = day.get("day", "")
            heading = f"Day {day_number}"
            if day.get("date"):
                heading += f" · {day['date']}"
            if day.get("title"):
                heading += f" — {day['title']}"
            with st.expander(heading, expanded=True):
                stops = day.get("stops", []) or []
                if not stops:
                    st.caption("No stops planned for this day.")
                for stop in stops:
                    time, detail = st.columns([1, 5])
                    time.markdown(
                        f'<div class="stop-time">{stop.get("time", "")}</div>',
                        unsafe_allow_html=True,
                    )
                    detail.markdown(f"**{stop.get('title', 'Activity')}**")
                    metadata = " · ".join(
                        value
                        for value in (stop.get("area", ""), stop.get("duration", ""))
                        if value
                    )
                    if metadata:
                        detail.markdown(f'<span class="muted">{metadata}</span>', unsafe_allow_html=True)
                    if stop.get("description"):
                        detail.write(stop["description"])
                    st.divider()

    with stays_tab:
        if not stays:
            st.info("No stay recommendations were returned.")
        for stay in stays:
            with st.container(border=True):
                st.markdown(f"### {stay.get('name', 'Accommodation')}")
                st.caption(
                    " · ".join(
                        value
                        for value in (
                            stay.get("accommodation_type", ""),
                            stay.get("area", ""),
                            f"⭐ {stay['rating']}" if stay.get("rating") else "",
                        )
                        if value
                    )
                )
                cost, nightly = st.columns(2)
                cost.metric("Estimated stay total", stay.get("estimated_total_cost", "—"))
                nightly.metric("Per night", stay.get("price_per_night", "—"))
                st.write(stay.get("description", ""))

    with activities_tab:
        if not activities:
            st.info("No activities were returned.")
        for activity in activities:
            with st.container(border=True):
                st.markdown(f"### {activity.get('name', 'Activity')}")
                st.caption(
                    " · ".join(
                        value
                        for value in (
                            activity.get("category", ""),
                            activity.get("area", ""),
                            activity.get("estimated_duration", ""),
                        )
                        if value
                    )
                )
                st.write(activity.get("description", ""))
                if activity.get("estimated_cost") is not None:
                    st.caption(f"Estimated cost per person: {activity['estimated_cost']}")

    with places_tab:
        if not places:
            st.info("No places were returned.")
        for place in places:
            with st.container(border=True):
                st.markdown(f"### {place.get('name', 'Place')}")
                st.caption(" · ".join(value for value in (place.get("category", ""), place.get("area", "")) if value))
                st.write(place.get("description", ""))

    with st.expander("View complete trip data"):
        st.json(result)
