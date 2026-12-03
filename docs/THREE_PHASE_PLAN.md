# Health Nova improvement plan

## Phase 1 - Measure care routing

Freeze a set of synthetic scenarios for the live rule flow. Record emergency recall, under-triage, and incorrect care routes. The baseline should expose known failures before the implementation changes. Synthetic cases are an engineering regression check. A clinician must review clinical labels before any claim about care safety.

**Completion check:** The same cases run without network calls, and the initial report is saved. Commit and push the benchmark and baseline.

## Phase 2 - Improve the symptom flow

Let people start symptom intake without an account. Keep clear warning signs above the questions. Ask a targeted question when warning status, severity, or basic injury function is uncertain. Explain how the selected next step relates to the answer.

**Completion check:** Repeat the frozen benchmark, exercise follow-up replies, and check unauthenticated access and emergency precedence. Commit and push the flow and updated report.

## Phase 3 - Improve facility discovery

Add source, verification date, and published contact details for selected Bengaluru facilities. Expand coverage with verifiable listings. Keep H3 for candidate selection and compare straight-line ordering with optional driving estimates for those same facilities. Distances remain available if routing is unavailable.

**Completion check:** Verify category filtering, local data, road-time ordering with simulated results, timeout fallback, and location-sharing behavior. Live road-time comparison requires a configured provider key and explicit request to share location. Commit and push the facility update.

## Scenario sources and limits

- [NHS emergency warning signs](https://www.nwas.nhs.uk/services/urgent-and-emergency-care-999/when-to-call-999/)
- [NHS sore throat guidance](https://www.nhs.uk/symptoms/sore-throat/)
- [NHS common cold guidance](https://www.nhs.uk/conditions/common-cold/)
- [NHS sprains and strains guidance](https://www.nhs.uk/conditions/sprains-and-strains/)

The cases use invented inputs. Expected outcomes are engineering expectations for the current feature scope. A summary result means the app cannot suggest a specific route for that input. It does not indicate that care is unnecessary.

## Results

| Check | Baseline | After guided follow-ups |
| --- | ---: | ---: |
| Scenarios matched | 26 of 32 | 32 of 32 |
| Expected emergencies matched | 12 of 13 | 13 of 13 |
| Under-triage cases in the suite | 2 | 0 |

See [baseline data](CARE_BASELINE.json) and the [Phase 2 report](CARE_PHASE_2.json).

The directory now includes eight selected Bengaluru hospitals. The road-ranking regression uses the same two simulated candidates: distance puts the facility 1.1 km away first, but the mock driving estimates put the 2.2 km facility first (6 min versus 20 min). This verifies ordering and fallback behavior. It does not measure actual Bengaluru traffic or show a real travel-time improvement.
