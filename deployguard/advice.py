"""Request optional AI advice using predefined rule descriptions only."""

import json
import os
from collections import Counter
from urllib.error import URLError
from urllib.request import Request, urlopen

from deployguard.validation import DEDUCTIONS, RULES, SCHEMA

IMPACT = {
    "INPUT": "The validator cannot check individual settings until it can read the file.",
    "REQUIRED": "A missing required setting makes the configuration incomplete under this profile.",
    "TYPE": "The application may reject the value or interpret it differently from what you intended.",
    "SERVER_PORT": "An out-of-range port cannot be used to bind the application's listener.",
    "DB_PORT": "An out-of-range port prevents the application from opening the intended database connection.",
    "HARDCODED": "Anyone with access to the file could read the credential if it is real.",
    "WEAK": "A real credential with this pattern may be easier to guess.",
}


def describe_finding(finding):
    step = {key: finding[key] for key in ("rule_id", "path", "severity", "title", "explanation", "correction")}
    step["impact"] = IMPACT.get(step["rule_id"])
    path = step["path"]
    field = SCHEMA
    for key in path.removeprefix("$.").split("."):
        field = field.get("properties", {}).get(key, {})
    if step["rule_id"] in {"REQUIRED", "TYPE"} and field:
        expected = {
            "object": "a mapping (an object with named settings)",
            "boolean": "a Boolean (true or false, without quotes)",
            "integer": "a whole number without quotes",
            "string": "a text value",
        }[field["type"]]
        if step["rule_id"] == "REQUIRED":
            step["explanation"] = f"The application profile requires {path}, but the field is missing."
        step["correction"] = f"Set {path} to {expected}."
        if field.get("required"):
            step["correction"] += f' Include these keys: {", ".join(field["required"])}.'
        if field.get("enum"):
            step["correction"] += f' Allowed values: {", ".join(field["enum"])}.'
    return step


def rule_guidance(result):
    issues = sorted(result["issues"], key=lambda item: list(DEDUCTIONS).index(item["severity"]))
    counts = Counter(item["severity"] for item in issues)
    blockers = counts["Critical"] + counts["Error"]
    tally = ", ".join(f"{counts[level]} {level.lower()}" for level in DEDUCTIONS if counts[level])
    assessment = f'{result["status"]} · {result["score"]}/100'
    if tally:
        assessment += f" · {tally}"
    if blockers:
        summary = f"Resolve the {blockers} blocking {'finding' if blockers == 1 else 'findings'} below, then run validation again."
    elif counts["Warning"]:
        summary = "Validation passed with warnings. Review the affected settings before release."
    elif issues:
        summary = "Validation passed. The remaining findings are informational."
    else:
        summary = "All application configuration checks passed. No changes are required by this profile."

    note = None
    root_fields = {f"$.{name}" for name in SCHEMA["required"]}
    missing_root = {item["path"] for item in issues if item["rule_id"] == "REQUIRED"} & root_fields
    if result.get("filename", "").lower() in {".travis.yml", ".travis.yaml"} and missing_root:
        note = (
            "This appears to be a Travis CI pipeline file. DeployGuard checked it against its application "
            "configuration profile, so these missing application fields reflect a profile mismatch. "
            "Use Travis CI's configuration validator for the pipeline, or upload your application's configuration here."
        )
    return {"source": "Rule-based fallback", "summary": summary, "assessment": assessment,
            "profile_note": note, "steps": [describe_finding(item) for item in issues]}


def explain(result):
    fallback = rule_guidance(result)
    endpoint = os.environ.get("DEPLOYGUARD_AI_URL")
    model = os.environ.get("DEPLOYGUARD_AI_MODEL")
    if not endpoint or not model:
        return fallback
    headers = {"Content-Type": "application/json"}
    key = os.environ.get("DEPLOYGUARD_AI_KEY")
    if key:
        headers["Authorization"] = f"Bearer {key}"
    rule_counts = Counter(item["rule_id"] for item in result["issues"])
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": (
                "Explain these deterministic validation findings in plain English. "
                "Start with the cause of the outcome and prioritize up to three blocking rule groups. "
                "For each, describe the impact and give a concrete correction supported by the supplied rule. "
                "Keep the existing status and score. Do not invent affected fields, customer values, or root causes. "
                "Use short plain-text paragraphs or numbered lines."
            )},
            {"role": "user", "content": json.dumps({
                "status": result["status"], "score": result["score"],
                "rules": {rule_id: {"count": rule_counts[rule_id], "description": RULES[rule_id]}
                          for rule_id in sorted(rule_counts)},
            })},
        ],
        "max_tokens": 350,
    }
    try:
        request = Request(endpoint, data=json.dumps(payload).encode(), headers=headers, method="POST")
        with urlopen(request, timeout=15) as response:
            body = json.loads(response.read(64 * 1024))
        summary = body["choices"][0]["message"]["content"].strip()
        if summary and len(summary) <= 4000 and (not key or key not in summary):
            return dict(fallback, source="AI-generated", ai_summary=summary)
    except (OSError, URLError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        pass
    return fallback
