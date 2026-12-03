# Health Nova

Health Nova is an educational symptom-triage prototype built with FastAPI, scikit-learn, and a lightweight HTML/JavaScript frontend. It is not a medical device and does not provide a diagnosis or replace professional care.

## Current status

This repository is being prepared for a staged rebuild. The current chat endpoint returns a disease label from a text classifier. Emergency detection, precaution lookup, translation, and the LLM adapter exist as separate modules but are not integrated into the chat flow. The current login and signup pages are demonstration-only and do not authenticate users.

## Project layout

- `backend/` — FastAPI API, preprocessing, model training, and service modules
- `backend/data/` — symptom and precaution CSVs
- `backend/model/` — trained symptom classifier
- `frontend/` — static HTML, JavaScript, and CSS

## Run locally

From the project root, create and activate a Python virtual environment, then install the backend dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python -m uvicorn app:app --app-dir backend --reload
```

Open `frontend/index.html` in a browser. The current frontend calls `http://127.0.0.1:8000`.

## Safety

Do not use the current model output to make health decisions. Its predictions have not been clinically validated. If symptoms may be urgent or life-threatening, contact local emergency services or a qualified healthcare professional.
