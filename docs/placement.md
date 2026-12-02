# Placement preparation

## Resume project entry

**DeployGuard AI · Intelligent Configuration Validation Platform**

Python, Streamlit, SQLite, JSON Schema, PyYAML, Plotly, Pytest

- Built a local configuration readiness tool for JSON and YAML, with 18 deterministic finding identifiers covering input handling, schema violations and production security settings.
- Implemented severity-based scoring, masked configuration previews and automatic revalidation of suggested corrections.
- Developed a Plotly dashboard, persistent SQLite scan history and downloadable JSON reports.
- Implemented a Git-backed configuration gate that reuses the validator and publishes baseline deltas in JSON. Verified pass and fail behavior locally against committed configuration changes.

## Explain the project

**One line.** DeployGuard AI checks application configuration files for errors and security issues before release.

**20 seconds.** A team uploads JSON or YAML, and my application checks required fields, allowed values and production safety settings. It gives the file a score, explains what needs fixing and saves the result in a local history.

**60 seconds.** DeployGuard AI addresses a common release problem. A configuration can parse successfully and still contain a bad port, a missing database setting or production debug mode. The parser reads JSON and YAML into a Python dictionary. JSON Schema checks the structure, and Python rules check production flags and possible credentials. Each issue has a severity and a suggested correction. The same engine revalidates a corrected draft. Streamlit displays results and trends from SQLite. An optional model explains fixed rule descriptions, so the deterministic result works offline.

**Two minutes.** Start with a valid-looking file that uses port zero. Explain that syntax checking accepts its JSON structure, while a range check rejects the value. Walk through upload, bounded parsing, schema validation, production checks, severity classification and scoring. Show how a malformed upload gets a normal failure report, and how a production debug flag can be corrected in a draft without changing the source. Explain that the score starts at 100 and deductions depend on severity. Show how SQLite preserves results after a restart and Plotly aggregates the history. End by describing the AI boundary. The request contains rule descriptions, status and score. Raw configuration remains local. Model failures trigger predefined guidance. The prototype covers one application profile and validates readiness settings without probing deployments.

## Code walkthrough

| File | Read these functions | What to explain |
| --- | --- | --- |
| `app.py` | `dashboard`, `show_report` | Streamlit reruns the script on interaction. Session state stores the current scan and parsed input. |
| `deployguard/scans.py` | `scan` | Translates parser failures into normal report findings and adds metadata. |
| `deployguard/validation.py` | `parse_config`, `validate`, `result_for` | Parsing handles data format. Schema and production checks find issues. Aggregation assigns status and score. |
| `deployguard/validation.py` | `preview`, `suggested_config` | The preview masks free text. The draft uses a deep copy and proposed values are revalidated. |
| `deployguard/history.py` | `connect`, `save`, `recent`, `save_advice` | SQLite creates the table on demand, writes with bound values and returns earlier reports. |
| `deployguard/advice.py` | `explain` | Fixed metadata is sent only on request. A malformed response or timeout produces fallback guidance. |
| `tests/` | Sample and integration cases | Parameterized cases compare expected outcomes. Mocks simulate the model. Streamlit testing exercises the UI. |

## Interview questions

1. **What problem does it solve?** It catches bad configuration before the release and provides a reproducible review record.
2. **Who uses it?** Developers, testers and release engineers who check application settings.
3. **Why choose this project?** It demonstrates file processing, backend logic, persistence, UI, testing and an optional AI integration in one workflow.
4. **What is a configuration?** Data that controls runtime behavior, such as ports, credentials or logging.
5. **What is JSON?** A structured format for objects, arrays and scalar values.
6. **What is YAML?** A human-oriented format that commonly uses indentation for nested settings.
7. **What does JSON Schema do?** It defines what fields are required, how they are typed and what values they can take.
8. **How can one schema validate YAML?** Both parsers convert the document into Python values before validation.
9. **How is parsing different from validation?** Parsing checks whether the document can be read. Validation checks what the parsed values mean for the profile.
10. **What happens on malformed input?** The parser returns a generic, sanitized input error that becomes a failed scan.
11. **Why reject duplicate keys?** Otherwise later entries can silently replace earlier values.
12. **Why reject aliases?** The profile uses plain trees and limits complexity introduced by shared or recursive YAML structures.
13. **What does deterministic mean here?** The same parsed input produces the same issue list, status and score.
14. **How do you check for missing fields?** JSON Schema identifies required sections and keys, which the engine maps into issue paths.
15. **What makes a scan fail?** A Critical or Error finding.
16. **What does a warning mean?** A concern to review that can coexist with a passing result.
17. **How is the score computed?** Deduct 25 per Critical, 15 per Error and 5 per Warning from 100, with a zero floor.
18. **What security rules run in production?** Debug should be off, server and database TLS should be on and logging should avoid DEBUG.
19. **How are potential secrets found?** Common credential-like field names and nonempty literal strings are flagged.
20. **What is an environment reference?** A placeholder like `${DB_PASSWORD}` that points at a value supplied at runtime.
21. **How are secrets handled in reports?** Reports contain predefined issue text and known paths. They omit uploaded values.
22. **What does the AI receive?** Static rule descriptions, status and score.
23. **Why use AI?** It can summarize findings and explain why they matter in plain language.
24. **What if the explanation is wrong?** The report keeps the deterministic outcome. Users review suggestions before acting.
25. **What if the provider fails?** The app labels and displays predefined fallback guidance.
26. **How are API credentials configured?** Through process environment variables, with the key sent as a bearer header for providers that require it.
27. **How are drafts made?** The engine copies the configuration, changes supported settings and revalidates the copy.
28. **How are unknown customer values handled?** Customer-specific settings require manual input. Credential fixes can insert environment references.
29. **Why Python?** It offers straightforward file parsing, schemas, SQLite integration and testing.
30. **Why Streamlit?** It provides a local upload and dashboard UI within the same Python application.
31. **Why SQLite?** An embedded database persists history with minimal local setup.
32. **How do queries avoid injection?** Values are passed separately through SQL placeholders.
33. **How is the dashboard built?** It aggregates saved results by status, severity and UTC scan date.
34. **What do tests cover?** Sample outcomes, malformed inputs, type checks, scores, confidentiality, persistence, corrections and AI behavior.
35. **Why mock the provider?** It keeps the suite repeatable and allows both success and failure scenarios without credentials.
36. **What was a design challenge?** Giving users enough detail to fix settings while avoiding raw credential values in reports and AI requests.
37. **How would you integrate CI?** Call the validator from a CLI and use a failure exit code to block the pipeline when needed.
38. **How would this scale?** Separate the validation jobs from the interface, add access controls, then choose shared storage based on workload.
39. **What are the limitations?** It checks one profile and uses heuristic credential detection. Runtime infrastructure checks fall outside the prototype.
40. **What was your contribution?** Explain your actual role in choosing scope, directing AI-assisted development, running the demo and reviewing behavior. Mention the code you can explain and the checks you personally performed.
