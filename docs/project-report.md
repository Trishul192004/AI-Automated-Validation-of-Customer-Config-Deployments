# AI-Automated Validation of Customer Config & Deployments (OPF SIT)

## Abstract and introduction

DeployGuard AI is a locally executable configuration readiness prototype. It combines structured validation, security checks and optional language model explanations in one Streamlit application. Configuration files describe how an application starts, connects to dependencies and handles runtime settings. Reviewing these inputs before a release reduces predictable setup errors.

## Problem and objectives

Manual configuration review depends on a checklist and the reviewer's familiarity with the system. Syntax errors can stop a parser, while semantically valid settings can still misconfigure the application. DeployGuard AI applies a shared profile, gives each finding a severity and retains evidence for follow-up. Its objectives are repeatable decisions, clear remediation, safe file handling and a workflow straightforward enough to demonstrate locally.

## Requirements and solution

The prototype accepts JSON, YAML and YML, validates one generic application profile, classifies findings, computes a score, offers explanations, previews safe corrections, and rechecks the draft. SQLite powers history and Plotly analytics. Reports download as JSON. Non-functional requirements include bounded input, safe YAML construction, parameterized SQL, local operation, sanitized output, graceful provider failures and consistent results for identical parsed content.

## Architecture and modules

The [README](../README.md) includes architecture and workflow diagrams. Streamlit handles user interaction. The scan module routes parsing failures into a report. The validation module runs the schema and security rules and computes status and score. The history module initializes SQLite on access, saves reports, and retrieves records for the interface. The advice module issues an optional synchronous chat-completions request and returns fallback text on configuration, transport or response errors.

## Profile and algorithm

The top-level document is an object. Required sections and fields follow.

| Section | Fields |
| --- | --- |
| Root | `environment` must be development, staging or production |
| `server` | `port` (1–65535), `debug` and `tls` (Booleans), `timeout_seconds` (1–300) |
| `database` | Nonblank `host`, `name`, `username`, `password`, plus `port` (1–65535) and Boolean `tls` |
| `logging` | `level` is DEBUG, INFO, WARNING, ERROR or CRITICAL |
| Optional `resources` | `replicas` (1–50) and `memory_mb` (at least 64) when present |

Numeric ranges use JSON Schema integer semantics. Unknown fields are permitted for application-specific settings and checked for credential-like field names. Parsing rejects files over 256 KiB, unsupported suffixes, invalid UTF-8, malformed documents, duplicate keys, non-object roots, non-finite numbers, non-JSON YAML values, YAML aliases and excessive nesting.

The 18 finding identifiers are INPUT, REQUIRED, TYPE, EMPTY, ENVIRONMENT, SERVER_PORT, DB_PORT, TIMEOUT, MEMORY, REPLICAS, LOG_LEVEL, PROD_DEBUG, SERVER_TLS, DB_TLS, HARDCODED, WEAK, VERBOSE_LOG and NO_RESOURCES. Findings are sorted by severity, path and rule ID. Critical describes a serious production risk. Error describes a blocking configuration problem. Warning highlights a concern that can pass review. Information records context. Status is FAIL for Critical or Error, PASS WITH WARNINGS if Warning is the highest severity, and PASS otherwise. Starting at 100, each Critical deducts 25, Error 15, Warning 5 and Information 0. The floor is zero.

## Database and reports

The `scans` table has an integer primary key, UTC timestamp, status, score and JSON report. The report includes the filename, profile, issue count, severity counts, findings and optional advice. SQLite generates IDs and saves updates inside transactions. The download includes the saved report and scan metadata. Dashboard metrics and charts derive from the same records. The warnings card includes failed scans that also contain warnings.

## Security and AI

Production checks cover the debug flag, disabled TLS and debug-level logs. Credential fields are identified by common names including password, token and API key. Literal strings trigger findings and weak password patterns produce an additional warning. Environment references such as `${DB_PASSWORD}` pass the inline-secret check. References are structural placeholders whose actual values must be set by the application operator.

The YAML loader extends SafeLoader to constrain parsing, and the report excludes raw values and custom field names. Uploaded documents stay in local session memory. The AI endpoint receives only fixed rule descriptions, overall status and score. The model supplies plain-language guidance, while validator output controls the outcome. The deterministic draft fixes production flags and replaces detected literal credentials with placeholders. Revalidation uses the complete in-memory draft and the UI shows a redacted projection. Customer-specific connection settings are resolved by the user.

## Testing and verification

See [verification](verification.md) for executed checks and pending criteria. The sample matrix is versioned in the README and checked by pytest. The cases include accepted and rejected file formats, scores, malformed data, credential redaction, SQLite persistence and provider failures. Mocked requests exercise the response contract.

## Advantages, limitations and future scope

The tool gives a repeatable review with actionable findings, history and a portable report. It validates one generic profile, uses a simple scoring scale and applies credential heuristics. It cannot verify network reachability, certificates, live environment variables or actual deployment behavior. Additional profiles and a CI entry point could extend coverage after requirements are defined.

## Screenshots and conclusion

The [demo guide](demo.md) lists the application screens and sample inputs. The project demonstrates how deterministic checks can enforce application configuration rules while optional AI makes findings easier to interpret.
