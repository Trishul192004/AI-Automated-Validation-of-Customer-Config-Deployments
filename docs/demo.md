# Demonstration and screenshot checklist

## Four-minute script

1. **0:00–0:30 · Dashboard.** “A configuration can be valid JSON and still stop a release. DeployGuard AI checks application settings before deployment. These dashboard metrics come from local scan history.”
2. **0:30–1:10 · Successful validation.** “I’ll upload `samples/valid.yaml`. The required fields, types and production-specific rules produce a pass. The score starts at 100 and findings deduct points by severity.”
3. **1:10–1:40 · Mixed findings.** “`samples/mixed.json` has a server port of zero and debug-level production logging. The invalid port blocks the scan. The logging issue is a warning.”
4. **1:40–2:50 · Security and corrections.** “`samples/security.json` contains unsafe production choices. The report shows affected fields without exposing the password. The draft turns off debug, enables TLS and inserts a password reference. The same engine validates the draft again.”
5. **2:50–3:20 · Guidance.** “Explain findings adds plain-English guidance. The visible source label tells me whether it came from the configured LLM or the rule-based fallback. The scan result stays deterministic.”
6. **3:20–4:00 · History and report.** “The scans survive a restart in SQLite. I can open a previous scan, download the JSON report and check the trends on the dashboard. This prototype checks one agreed configuration profile.”

## Screenshots

Use **Run sample scan** on the dashboard to save a synthetic security scan and open its results. Use **AI guidance** for explanations and **Configuration & corrections** to compare the original and draft scores.

Open **Compare Scans → Sample comparison** to show why a better score can still represent a blocked candidate. Switch between **New** and **Resolved** findings and download the comparison. The README's pull-request walkthrough shows how to demonstrate the same comparison in GitHub Actions.

Capture screenshots from a local run with synthetic files. Suggested captures are the populated dashboard, file uploader, valid YAML result, mixed-finding report, security findings, guidance with its source label, revalidated draft, scan history, downloaded JSON and terminal test summary.
