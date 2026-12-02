"""Request optional AI advice using predefined rule descriptions only."""

import json
import os
from urllib.error import URLError
from urllib.request import Request, urlopen

from deployguard.validation import RULES


def explain(result):
    fallback = {"source": "Rule-based fallback", "summary": (
        f'{result["status"]} with a health score of {result["score"]}/100. '
        "Use the explanations and recommended corrections in the issue list."
    )}
    endpoint = os.environ.get("DEPLOYGUARD_AI_URL")
    model = os.environ.get("DEPLOYGUARD_AI_MODEL")
    if not endpoint or not model:
        return fallback
    headers = {"Content-Type": "application/json"}
    key = os.environ.get("DEPLOYGUARD_AI_KEY")
    if key:
        headers["Authorization"] = f"Bearer {key}"
    rule_ids = sorted({item["rule_id"] for item in result["issues"]})
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": (
                "Explain these deterministic validation findings in plain English. "
                "Describe why they matter and suggest corrections using the supplied rules. "
                "Keep the existing status and score. Do not invent customer values. Use plain text."
            )},
            {"role": "user", "content": json.dumps({
                "status": result["status"], "score": result["score"],
                "rules": {rule_id: RULES[rule_id] for rule_id in rule_ids},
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
            return {"source": "AI-generated", "summary": summary}
    except (OSError, URLError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        pass
    return fallback
