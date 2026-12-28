# Health Nova

Health Nova offers general home care information, links to nearby care, and a symptom summary users can share with a healthcare professional. This educational project cannot diagnose a condition or rule out an emergency.

<img src="https://raw.githubusercontent.com/sandeepklr12345-gif/sandeepklr12345-gif/58e17ee3f0b63732ab9feb02069dbad16c84ff58/metro/routes/clinic.svg" width="100%" alt="" />

## Run locally

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and choose **Continue as guest** to try the care flow. Accounts are optional. To test an account, use a demo email and a password of at least 12 characters. API docs are available at http://127.0.0.1:8000/docs.

## Enable Groq

In PowerShell 7, set the key in the terminal that starts Uvicorn:

```powershell
$env:GROQ_API_KEY = Read-Host "Groq API key" -MaskInput
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

The default model is `openai/gpt-oss-20b`. Set `GROQ_MODEL` to override it. LangGraph runs the routing on the server, and the Groq call receives the same fixed catalogue for each eligible request. Groq can order the cards. The app decides eligibility, retains only approved text, and uses local ordering when the key is missing or the provider fails.

### Home care and medicine information

For mild adult cold-like symptoms, LangGraph first checks the care route, then Groq orders the public home-care and medicine catalogue for signed-in users. The UI identifies whether Groq ordering or local fallback was used. Guest users get the same source-backed content without an external model call. This is constrained LLM assistance, not free-form generated treatment.

Sore-throat home-care options include warm lemon/honey drinks and salt-water gargling. The separate medicine section can show general paracetamol information for an adult sore throat only after the user selects that they are 18 or older and reports none of the listed medicine-safety factors. Unknown details, reported risk factors, or risk mentions in the symptom text withhold named medicine information. This short screen is not a complete medical history or interaction checker: a pharmacist must confirm suitability. The model cannot add medicines, doses, antibiotics, diagnoses or prescriptions. Emergency and worsening-symptom routes bypass this section.

Sources: [NHS common cold](https://www.nhs.uk/conditions/common-cold/) and [NHS paracetamol for adults](https://www.nhs.uk/medicines/paracetamol-for-adults/), consulted 3 December 2026. Raw symptoms and medicine-safety answers remain local and are not sent to Groq.

## How it works

- FastAPI serves the pages and API from the same origin.
- Accounts and expiring sessions persist in a local SQLite database. Passwords are salted and hashed using scrypt. The session cookie is HTTP-only and is marked Secure when the server sees HTTPS.
- Symptom text is processed locally for each request and is not saved in the account database or sent to Groq. Google Maps opens only when clicked. Wider searches send the care category and optional area, while directions links send the selected facility's coordinates.
- **Find near me** asks for browser location after the user clicks. Health Nova uses [H3](https://h3geo.org/docs/quickstart/) to sort up to five category matches within a 7 km straight-line limit. It does not save the exact location.
- The app checks a [small Bengaluru directory](backend/data/bengaluru_facilities.json) first. Each entry lists the hospital's published sources for emergency and orthopedics services and the source of its map position. These are selected listings and service availability may change.
- The local directory has eight selected hospitals, including Whitefield and JP Nagar. It shows each hospital's published phone number, source link, and the date its published information was checked. A source check is not confirmation that the department has space or a clinician available now.
- If the Bengaluru directory has no match, [Overpass](https://overpass.private.coffee/) receives the center of a larger H3 cell and returns listings from [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Orthopedics and emergency results require relevant map tags. Each nearby result opens directions to that facility. If live lookup fails, the wider Maps search opens below the result.
- A user can indicate an emergency directly. The app checks for a small set of warning phrases first. It asks a follow-up question for some unclear phrases, uncertain cold symptoms, and injuries with unclear movement or weight bearing. This limited rule set can still miss warning signs. The response explains the reason for its next step.
- Guests can use the care flow and the built-in Bengaluru directory. Signing in enables the optional Groq card ordering and the wider Overpass directory lookup.
- The emergency prompt directs users to call local emergency services first. An optional Maps search helps users look up an emergency department if the dispatcher advises travel. See [NHS emergency guidance](https://www.nhs.uk/nhs-services/urgent-and-emergency-care-services/when-to-call-999/).
- The self-care route covers selected mild adult cold symptoms and uses [NHS common cold guidance](https://www.nhs.uk/conditions/common-cold/). For medicines, the app directs the user to a pharmacist. Prescriptions require a qualified clinician.
- Bone and joint concerns can open an orthopedics search. Possible fractures or concerning injury signs prompt urgent assessment, based on [NHS injury guidance](https://www.nhs.uk/conditions/sprains-and-strains/).

## Demo inputs

| Symptoms | Selection | Expected result |
| --- | --- | --- |
| Mild sore throat and runny nose | Mild symptoms in an adult | Home care cards and a pharmacist suggestion |
| Knee joint pain | I'm unsure | Find orthopedics near me, with a wider Google Maps search available |
| Twisted my ankle and cannot put weight on it | I'm unsure | Urgent injury assessment and hospital search |
| Bone is sticking out of my leg | Mild symptoms in an adult | Emergency prompt with a secondary emergency department search |

## Optional driving estimates

Set `GOOGLE_ROUTES_API_KEY` in the Uvicorn terminal only if you have enabled the [Google Routes API](https://developers.google.com/maps/documentation/routes/get-api-key) and its billing. Signed-in users can then choose to send their exact location and the shortlisted facility coordinates to Google Maps for driving estimates. Emergency lookups use distance ordering. Rankings stay by distance if the key is absent, the user leaves the option unchecked, or an estimate is unavailable. Estimates are calculated for the displayed candidates and are not stored.

## Evaluate care routing

```powershell
python -m backend.evaluate_care --strict
python -m unittest discover -s backend -t . -v
node --test frontend/frontend.test.cjs
```

The HTTP tests use a temporary account database. External provider responses and browser location are mocked; the tests do not transmit locations or require API keys. Node.js is needed only for the frontend checks. See [the reevaluation report](docs/REEVALUATION.md) for results and remaining verification limits.

If an existing `.venv` or `venv` reports "No Python at" a different user's path, it was copied from another machine and must be recreated locally. For this workspace, the installed `python` passed the application checks and can run `python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000`. For a fresh installation, create a new environment and install the requirements using the setup commands above.

See the [three-phase plan](docs/THREE_PHASE_PLAN.md), [baseline](docs/CARE_BASELINE.json), and [Phase 2 report](docs/CARE_PHASE_2.json). The synthetic scenarios and mocked route responses are engineering checks.

## Evaluate the legacy classifier

```powershell
.\.venv\Scripts\python.exe -m backend.evaluate_classifier
```

The script evaluates a TF-IDF and Multinomial Naive Bayes pipeline and writes per-class results to [docs/MODEL_EVALUATION.json](docs/MODEL_EVALUATION.json). The classifier remains separate from the user-facing flow. The CSV precautions, translation adapter, and LLM adapter are retained as research materials. The app does not present unreviewed treatment advice or send symptom text to external services.

This setup is for a local demonstration. A public service would need separate work on deployment security, privacy, and clinical review.

If you are updating a running copy for the nearby finder, run `python -m pip install -r backend/requirements.txt` with the Python environment that starts Uvicorn. Restart Uvicorn and refresh the page so the new endpoint is available.
