# Health Nova — Implementation Plan

## Product boundary

Build an educational symptom-triage prototype. It can organize symptom information and provide conservative next-step guidance, but it must not present model output as a diagnosis or claim clinical validation.

## Revised sequence and acceptance criteria

1. **Repository foundation**
   - Keep virtual environments, editor state, caches, and secrets out of Git.
   - Document the current behavior and local startup instructions.
   - Create a clean initial commit before feature work.

2. **Safety-first API flow**
   - Validate and normalize user input.
   - Run conservative emergency escalation before any model prediction.
   - Return clear limitations and urgent-care guidance; avoid treatment claims.
   - Acceptance: emergency phrases are handled predictably and safety messaging is always visible.

3. **Model evaluation and uncertainty**
   - Inspect label distribution and dataset quality; create a reproducible train/validation evaluation.
   - Report per-class metrics and confusion cases, not just a single accuracy number.
   - Do not emit a disease suggestion when confidence is weak or the message is outside supported symptoms.
   - Acceptance: evaluation results are saved and the API response distinguishes low confidence from a prediction.

4. **Useful symptom guidance**
   - Connect precaution lookup only after the predicted label is accepted, and phrase it as general information.
   - Keep translation and any LLM integration optional; do not let an LLM generate diagnoses or emergency decisions.
   - Acceptance: advice is traceable to local data and failures degrade safely.

5. **Functional account flow**
   - Replace fake browser redirects and in-memory plain-text passwords with persistent storage and secure password hashing, or remove account claims if accounts are not required for the product.
   - Acceptance: signup, login, logout, and restart behavior work through the API.

6. **Frontend integration and accessibility**
   - Connect signup/login and chat to the API; show validation, loading, and failure states.
   - Present emergency and uncertainty messages clearly on desktop and mobile.
   - Acceptance: a user can complete the documented flow from the UI without bypassing authentication.

7. **Verification and handoff**
   - Add automated checks for API contracts, emergency handling, authentication, and model response behavior.
   - Run the checks and record exact results, setup steps, limitations, and demo script.
   - Acceptance: documented behavior matches verified behavior.

## Plan review notes

The initial idea was to connect every existing module and polish the UI. That was reordered because model confidence and emergency behavior are safety-critical, while an LLM is optional and could increase risk. Authentication comes after the core response contract so we do not build a polished account flow around unsafe outputs. Model evaluation is a gate before predictions are presented as useful. Each phase has an observable acceptance criterion to prevent “feature complete” from meaning only “the server starts.”

## Scope after the dataset review

The first release delivers structured symptom summaries, emergency guidance, and local accounts. The dataset contains 4,920 rows and only 304 distinct symptom sets. Cross-validation on the deduplicated data measures this corpus. The features still resemble one another across folds and differ from the natural-language reports a user would type. The model, precautions CSV, translator, and LLM adapter remain separate from the release. Any future personal health guidance needs appropriate evaluation and review. See [MODEL_EVALUATION.json](MODEL_EVALUATION.json) for the measured results.
