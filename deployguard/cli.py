"""Local validator and pull-request gate."""

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path, PurePosixPath

from deployguard.comparison import compare_reports
from deployguard.scans import scan
from deployguard.validation import MAX_BYTES, issue, result_for

EXTENSIONS = {".json", ".yaml", ".yml"}


def read_config(path):
    with path.open("rb") as source:
        return source.read(MAX_BYTES + 1)


def git(*args):
    result = subprocess.run(["git", *args], check=False, capture_output=True)
    if result.returncode:
        raise ValueError("Git could not read the requested commits or configuration blobs.")
    return result.stdout


def commit_ref(ref):
    return git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").decode().strip()


def git_scan(commit, path):
    entry = git("--literal-pathspecs", "ls-tree", "-z", commit, "--", path)
    if not entry.startswith((b"100644 blob ", b"100755 blob ")):
        return result_for([issue("INPUT", detail="Configuration must be a regular Git file.")])
    spec = f"{commit}:{path}"
    size = int(git("cat-file", "-s", spec))
    # The parser returns the normal oversized-file finding without copying a large blob.
    content = bytes(MAX_BYTES + 1) if size > MAX_BYTES else git("cat-file", "blob", spec)
    return scan(path, content)[0]


def validate_changes(base, head):
    base, head = commit_ref(base), commit_ref(head)
    changes = git("diff", "--no-ext-diff", "--name-status", "--no-renames", "--diff-filter=ADMT",
                  "-z", base, head, "--", "configs/").split(b"\0")
    files = []
    for raw_status, raw_path in zip(changes[0::2], changes[1::2]):
        status = raw_status.decode("ascii")
        path = raw_path.decode("utf-8", errors="surrogateescape")
        if PurePosixPath(path).suffix.lower() not in EXTENSIONS:
            continue
        baseline = git_scan(base, path) if status != "A" else result_for([])
        candidate = git_scan(head, path) if status != "D" else result_for([])
        comparison = compare_reports(baseline, candidate)
        if status in {"A", "D"}:
            comparison["score_delta"] = None
        files.append({
            "path": path,
            "change": {"A": "added", "D": "removed", "M": "modified", "T": "type-changed"}[status],
            "baseline": baseline if status != "A" else None,
            "candidate": candidate if status != "D" else None,
            "comparison": comparison,
        })
    counts = Counter(item["candidate"]["status"] for item in files if item["candidate"] is not None)
    return {
        "base": base, "head": head, "files": files,
        "summary": {
            "changed": len(files), "validated": sum(counts.values()),
            "passed": counts["PASS"], "warnings": counts["PASS WITH WARNINGS"],
            "failed": counts["FAIL"],
        },
    }


def write_report(report, output):
    payload = json.dumps(report, indent=2, ensure_ascii=True) + "\n"
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    single = commands.add_parser("validate", help="Validate a local configuration file.")
    single.add_argument("file", type=Path)
    single.add_argument("--baseline", type=Path, help="Compare against an earlier configuration.")
    gate = commands.add_parser("gate", help="Validate changes to configurations between two Git commits.")
    gate.add_argument("--base", required=True)
    gate.add_argument("--head", default="HEAD")
    for command in (single, gate):
        command.add_argument("--output", type=Path, help="Write JSON to this path instead of stdout.")
    args = parser.parse_args(argv)
    try:
        if args.command == "gate":
            report = validate_changes(args.base, args.head)
            failed = report["summary"]["failed"] > 0
        else:
            report = scan(args.file.name, read_config(args.file))[0]
            if args.baseline:
                baseline = scan(args.baseline.name, read_config(args.baseline))[0]
                report = dict(report, baseline=baseline, comparison=compare_reports(baseline, report))
            failed = report["status"] == "FAIL"
        write_report(report, args.output)
    except (OSError, ValueError) as error:
        print(f"DeployGuard: {error}", file=sys.stderr)
        return 2
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
