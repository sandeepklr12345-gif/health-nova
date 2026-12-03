# Health Nova

Health Nova helps users prepare a symptom summary to share with a healthcare professional. This educational project cannot diagnose a condition or rule out an emergency.

## Run locally

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Create an account using a demo email and a password of at least 12 characters. Log in and enter a sample symptom description. The app returns either a summary or an emergency prompt. Log out when finished. API docs are available at http://127.0.0.1:8000/docs.

## How it works

- FastAPI serves the pages and API from the same origin.
- Accounts and expiring sessions persist in a local SQLite database. Passwords are salted and hashed using scrypt. The session cookie is HTTP-only and is marked Secure when the server sees HTTPS.
- Symptom text is processed for each request and is not saved in the account database. There are no external services in the symptom flow.
- A user can indicate an emergency directly. A limited phrase matcher can also surface an emergency prompt. It does not understand context or negation and can miss emergencies or flag non-urgent messages.
- The prompt refers users to their local emergency services. The emergency examples are based on [NHS ambulance guidance](https://www.nwas.nhs.uk/services/urgent-and-emergency-care-999/when-to-call-999/).

## Evaluate the legacy classifier

```powershell
.\.venv\Scripts\python.exe -m backend.evaluate_classifier
```

The script evaluates a TF-IDF and Multinomial Naive Bayes pipeline and writes per-class results to [docs/MODEL_EVALUATION.json](docs/MODEL_EVALUATION.json). The classifier remains separate from the user-facing flow. The CSV precautions, translation adapter, and LLM adapter are retained as research materials. The app does not present unreviewed treatment advice or send symptom text to external services.

This setup is for a local demonstration. A public service would need separate work on deployment security, privacy, and clinical review.
