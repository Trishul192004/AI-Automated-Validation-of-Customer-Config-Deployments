"""Compare sanitized reports without needing the original configurations."""

from collections import Counter


def finding_key(finding):
    return finding["rule_id"], finding["path"], finding["severity"]


def compare_reports(baseline, candidate):
    """Preserve multiplicity when several findings share a redacted path."""
    old = Counter(map(finding_key, baseline["issues"]))
    new = Counter(map(finding_key, candidate["issues"]))
    resolved, added, unchanged = [], [], []
    for item in candidate["issues"]:
        key = finding_key(item)
        if old[key]:
            old[key] -= 1
            unchanged.append(item)
        else:
            added.append(item)
    for item in baseline["issues"]:
        key = finding_key(item)
        if new[key]:
            new[key] -= 1
        else:
            resolved.append(item)
    return {
        "score_delta": candidate["score"] - baseline["score"],
        "new": added,
        "resolved": resolved,
        "unchanged": unchanged,
    }
