# Verification and acceptance

Verified on Windows with Python 3.12.14, Streamlit 1.68.0 and pytest 9.2.0.

```text
..........................                                               [100%]
32 passed in 12.46s
```

Run the suite again with `python -m pytest -q`. Streamlit started on `127.0.0.1:8501` and its health endpoint returned HTTP 200.

| Area | Acceptance result |
| --- | --- |
| Launch and dashboard | Server started and responded. Streamlit AppTest exercised the empty and populated dashboard, sample scan, three analytics charts, and history filters. |
| JSON, YAML and malformed files | Tests cover the parser and actual scan button logic with synthetic uploads supplied through the test harness. Eight sample outcomes match the README. |
| Findings, severity and score | Tests verify passing, warning and failing outcomes, bad types and numeric input, production security findings, secret redaction and the zero score floor. |
| Correction review | A security sample rated 5/100 produced a draft rated 100/100. Tests verified that the source stayed intact. |
| History and reports | Tests verified SQLite persistence across app sessions, report retrieval and the presence of download controls. |
| Optional AI | Tests exercised mocked provider success, curated request payloads and provider failure fallback. The UI test checked the structured fallback, and the Travis CI sample verified the profile-mismatch explanation. |
| CLI and Git gate | Tests executed the CLI against local files and synthetic commits. Blocking changes returned exit 1 with a JSON report. Passing changes, warnings and an empty change set returned exit 0. |
| Baseline comparisons | Tests verified repeated findings, score differences, added and removed Git files, and comparison screens using saved scans and samples. |
| Documentation and portfolio | README, setup steps, diagrams, technical report, demo script, screenshot checklist, resume entry and 40 interview Q&As are included. |

## Pending manual checks

- Browser file-picker and downloaded-file interaction, visual inspection, and screenshots. The browser connector could not establish the current URL during verification. The [demo checklist](demo.md) gives the steps for a local playback.
- Genuine LLM response. No provider was configured in the verification session. Configure an endpoint and model using the [README](../README.md#optional-ai-explanations), then select **Explain findings** and confirm the **AI-generated** source label.
- Hosted GitHub Actions check and artifact download. The workflow remains local until published. Use the README's pull-request walkthrough to verify both.
