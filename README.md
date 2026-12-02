# DeployGuard AI

**Official Project Title**

AI-Automated Validation of Customer Config & Deployments (OPF SIT)

DeployGuard AI checks application configuration files before deployment. A wrong port, missing database setting, or production debug flag can cause a failed release or expose internal details. This standalone prototype catches those issues locally and records what needs attention.

## Features

- JSON, YAML and YML uploads with safe parsing and a 256 KiB limit.
- One documented application profile with JSON Schema, security checks, severity and a deterministic health score.
- Redacted input and corrected draft previews with deterministic revalidation.
- Optional LLM explanations using predefined findings, with rule-based fallback.
- SQLite scan history, Plotly analytics and downloadable JSON reports.
- Baseline comparisons with new, resolved and unchanged findings, health deltas and JSON export.
- A command-line validator and GitHub Actions pull-request gate for tracked configurations under `configs/`.

## Architecture

```mermaid
flowchart LR
    A[Streamlit interface] --> B[Parser]
    B --> C[JSON Schema and configuration rules]
    C --> D[Severity, status and score]
    D --> E[(SQLite scan history)]
    E --> A
    D --> F[Optional LLM or rule-based fallback]
    F --> A
    A --> G[Suggested draft]
    G --> C
```

```mermaid
flowchart TD
    U[Upload configuration] --> P{Can the file be parsed?}
    P -->|Yes| V[Run schema and security checks]
    P -->|No| X[Create input finding]
    V --> S[Score and save scan]
    X --> S
    S --> R[Review findings and download report]
    R --> D[Review optional corrections]
    D --> V2[Revalidate draft in memory]
```

## Run locally

Use Python 3.12. Open a terminal in the repository root. If you have yet to download the project, clone it first.

```bash
git clone https://github.com/Trishul192004/AI-Automated-Validation-of-Customer-Config-Deployments.git
cd AI-Automated-Validation-of-Customer-Config-Deployments
```

**Windows PowerShell**

```powershell
py -3.12 --version
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
python -m streamlit run app.py
```

If PowerShell blocks activation, use `.\.venv\Scripts\python.exe` in place of each `python` command. If your installer supplies `python` but lacks `py`, check `python --version` and use `python -m venv .venv`.

**Ubuntu**

```bash
python3.12 --version
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python -m streamlit run app.py
```

Open **http://127.0.0.1:8501**. Select **New validation** to upload a configuration, or **Run sample scan** to review a synthetic security example. The scan appears in **Scan History** and updates the dashboard. Stop the app with Ctrl+C.

## Optional AI explanations

Set `DEPLOYGUARD_AI_URL` to a compatible chat-completions endpoint and `DEPLOYGUARD_AI_MODEL` to an installed or hosted model ID. Set `DEPLOYGUARD_AI_KEY` only when the endpoint requires a bearer token. Use HTTPS for a hosted endpoint. A running Ollama instance can use `http://localhost:11434/v1/chat/completions`. Find the local model ID in `ollama list`.

PowerShell example for Ollama, replacing the model ID with yours:

```powershell
$env:DEPLOYGUARD_AI_URL = "http://localhost:11434/v1/chat/completions"
$env:DEPLOYGUARD_AI_MODEL = "your-installed-model-id"
python -m streamlit run app.py
```

On Ubuntu, use `export DEPLOYGUARD_AI_URL="..."` and `export DEPLOYGUARD_AI_MODEL="..."`. Restart the app after changing environment variables. On **Validation Results**, open **AI guidance** and select **Explain findings**. A successful response is labeled **AI-generated**. Without a working provider, the same button returns **Rule-based fallback**. The API request contains rule IDs, predefined descriptions, status and score.

## Compare scans

Open **Compare Scans** and choose a baseline and candidate from saved history. **Sample comparison** previews the interaction with synthetic data and leaves history untouched. The comparison matches findings by rule, sanitized path and severity, retaining repeated matches. A score improvement can still leave a blocking finding.

## Command line and pull-request gate

Run these commands from the repository root with the project environment activated.

```bash
python -m deployguard.cli validate samples/valid.yaml
python -m deployguard.cli validate samples/security.json --baseline samples/valid.yaml --output config-gate-report.json
python -m deployguard.cli gate --base HEAD~1 --head HEAD --output config-gate-report.json
```

Exit codes are `0` for pass or pass with warnings, `1` if any candidate has a blocking finding, and `2` for a command, file, or Git error. Validation failures still produce the JSON report.

**Configuration gate** runs on pull requests. It compares the base commit to GitHub's proposed merge commit and reads changed JSON, YAML and YML files from Git under `configs/`. The committed `configs/application.yaml` supplies a safe baseline for trying it. Added and modified files go through the shared validator. Removed files appear as resolved findings and have no candidate score. Reports are available in the run's **deployguard-config-gate** artifact when produced, including on validation failure. The gate uses read-only repository permissions and has no AI or dashboard dependency.

To verify after publishing this branch, open a pull request that changes the example server port to `0`. Confirm the **Validate changed configurations** check fails and its artifact lists a new `SERVER_PORT` finding. Change the port to a valid value different from the base, such as `8443`, then confirm a passing check with one validated file. A repository maintainer can require the check in a branch rule to enforce it at merge time.

## Sample inputs

| File in `samples/` | Status | Score | Main finding |
| --- | --- | ---: | --- |
| valid.json | PASS | 100 | None |
| valid.yaml | PASS | 100 | None |
| missing.json | FAIL | 85 | Missing database section |
| invalid-values.json | FAIL | 70 | Port and memory out of range |
| security.json | FAIL | 5 | Production debug, TLS and inline password |
| malformed.yaml | FAIL | 85 | Invalid YAML syntax |
| mixed.json | FAIL | 80 | Invalid port and verbose production logging |
| warnings.json | PASS WITH WARNINGS | 95 | Verbose production logging |

For `mixed.json`, the report lists `SERVER_PORT` at `$.server.port` and `VERBOSE_LOG` at `$.logging.level`. The recommended port range is 1–65535. The logging correction can be previewed automatically, while the correct port requires application context.

## Repository structure

| Path | Purpose |
| --- | --- |
| `app.py` | Streamlit dashboard, upload, results and history |
| `deployguard/validation.py` | Input parsing, schema, security checks, scoring and drafts |
| `deployguard/scans.py` | Scan coordination and report metadata |
| `deployguard/history.py` | SQLite initialization, persistence and retrieval |
| `deployguard/advice.py` | Optional LLM calls and fallback |
| `deployguard/cli.py` and `deployguard/comparison.py` | Local validator, Git change gate and shared baseline comparison |
| `.github/workflows/configuration-gate.yml` and `configs/` | Pull-request workflow and validation scope |
| `samples/` | Synthetic demo configurations |
| `tests/` | Pytest and Streamlit smoke tests |
| `docs/` | Project report, demo and placement preparation |

## Tests and troubleshooting

Run `python -m pytest -q` from the repository root. The suite covers sample results, invalid inputs, severity, score, draft revalidation, redaction, SQLite, mocked provider behavior and dashboard navigation.

- **Python or imports missing**. Use Python 3.12 and make sure installation and launch use the same virtual environment.
- **Windows path-length error during installation**. Use a short virtual environment path, such as `py -3.12 -m venv "$env:TEMP\dg-ai"`. Then use `& "$env:TEMP\dg-ai\Scripts\python.exe"` in place of `python` while staying in the project folder.
- **Port occupied**. Run `python -m streamlit run app.py --server.port 8502` and open port 8502.
- **Database cannot open**. Run from a writable checkout or set `DEPLOYGUARD_DB` to a writable SQLite file path.
- **AI fallback**. Check endpoint, model ID, credentials and provider availability. The app waits up to 15 seconds for the request.
- **Unexpected YAML types**. Quote ambiguous values when you intend them to be strings. Use a single document without aliases.

## Security and limitations

The app stores timestamps, filenames, findings and optional advice in SQLite. Use synthetic filenames for demos. Raw uploaded configurations remain in the local session. Preview values that could contain credentials are masked. The app accepts one application profile, checks recognizable credential fields heuristically and validates configuration intent without contacting the infrastructure. The health score is a severity-weighted indicator. The corrected draft is an in-memory review, and reports are available in JSON. A second profile and a CI command-line entry point are future enhancements.

## Screenshots and project materials

See the [demo and screenshot checklist](docs/demo.md), [project report](docs/project-report.md) and [placement guide](docs/placement.md).

## GitHub workflow

The supplied repository already has an origin. Review changes before committing.

```bash
git status --short
git add app.py assets deployguard samples tests docs configs requirements.txt requirements-validation.txt README.md .env.example .gitignore .streamlit .github/workflows
git diff --cached
git commit -m "Build DeployGuard AI configuration validator"
git push origin main
```

For a fresh extraction without Git metadata, run `git init -b main` and add your intended remote with `git remote add origin <repository-url>`. To update the existing GitHub repository, start from a clone so the existing history is preserved.
