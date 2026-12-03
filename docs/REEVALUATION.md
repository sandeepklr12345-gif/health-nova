# Health Nova reevaluation - 3 December 2026

The local application passes the checks below. This is engineering verification, not clinical validation or confirmation that every external integration is available.

## Changes

- Bound frontend API requests to 20 seconds and always clear their timer. A stalled request now releases the form or search control through its existing error handling.
- Open the wider Maps fallback when location is unsupported, blocked, or times out.
- Direct Maps to the selected facility's coordinates instead of searching an ambiguous name/address again.
- Explicitly validate the Overpass response envelope before processing facility records.
- Make the backend importable for standard unittest discovery.
- Add HTTP integration, provider parsing, and frontend regression tests without new test dependencies.

## Results

| Check | Result |
| --- | --- |
| `python -m unittest discover -s backend -t . -v` | 25 passed |
| `node --test frontend/frontend.test.cjs` | 5 passed |
| `python -m backend.evaluate_care --strict` | 32/32 synthetic scenarios passed; 13/13 expected emergency routes |
| Python compilation and JavaScript syntax checks | Passed |
| Installed versions against backend/requirements.txt | Passed |

HTTP coverage includes pages/assets, account creation, duplicates, login, incorrect passwords, cookie attributes, logout invalidation, session rotation/expiry, origin checks, validation, guest follow-up, emergency routing, guest provider isolation, and the nearby-provider error response. Tests use a temporary SQLite database and do not change real accounts.

Provider tests cover Groq invalid/missing card IDs and timeouts; Overpass malformed/incomplete responses, area caching, specialty filtering, distance filtering and duplicate removal; Google route indexing, failures, opt-in and emergency exclusion. Frontend tests use a lightweight mocked DOM and geolocation: they are not a visual or real-browser acceptance test.

## Remaining limits

- Live Groq, Overpass, and Google Routes were not called in this review. Successful mocked tests do not establish current credentials, billing, quotas, connectivity, or provider uptime.
- Both existing virtual environments point to Python installations belonging to another Windows user. Verification used the installed Python 3.11.9. Recreate virtual environments on this machine before relying on their executables.
- Global `pip check` reports an unrelated Open WebUI/Pandas version conflict. Health Nova's own declared version constraints pass. The shared environment was not modified.
- The built-in directory remains eight selected Bengaluru facilities. It is not an exhaustive hospital directory or live capacity feed; directory contacts were not reverified in this code review.
- The legacy classifier, translator and generic LLM adapter remain outside the user-facing flow and were not retrained or live-tested in this pass.
- The rule-based care flow still has limited language and symptom coverage. Synthetic regression success does not establish diagnostic accuracy or suitability for clinical deployment.
- Local Git metadata is not synchronized with remote history. Publication uses an expected-parent GitHub update and does not reset the local index.

Restart the running server and refresh the page to load the changes.
