# Travelbrain
https://travelbrain1.vercel.app/
Travelbrain turns your destination, dates, group, budget, and interests into a
personalized day-by-day trip plan.

## Run the FastAPI app

From the repository root, install FastAPI and Uvicorn if they are not already
available in your Python environment. The same environment must also have the
existing LangGraph and LangChain Gemini workflow dependencies installed. Then
start the server:

```powershell
python -m pip install fastapi uvicorn
python -m uvicorn backend.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) for the planner.
Interactive API documentation is available at
[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

Set `GEMINI_API_KEY` in `backend/.env` or the repository-root `.env` to enable
destination, accommodation, and activity research. Trip generation uses the
existing LangGraph workflow in `backend/graph.py`.

## Run the Streamlit app

The original Streamlit interface is also available:

```powershell
streamlit run backend/stream.py
```
