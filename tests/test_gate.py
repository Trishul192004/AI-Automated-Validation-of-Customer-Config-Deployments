import json
import shutil
import subprocess
import sys
from pathlib import Path

from deployguard.comparison import compare_reports
from deployguard.validation import issue, result_for

ROOT = Path(__file__).resolve().parents[1]


def test_comparison_counts_repeated_redacted_paths():
    finding = issue("HARDCODED", "$.<custom field>")
    baseline = result_for([finding, finding, issue("WEAK")])
    candidate = result_for([finding, issue("SERVER_PORT")])
    delta = compare_reports(baseline, candidate)
    assert [item["rule_id"] for item in delta["resolved"]] == ["HARDCODED", "WEAK"]
    assert [item["rule_id"] for item in delta["new"]] == ["SERVER_PORT"]
    assert len(delta["unchanged"]) == 1
    assert delta["score_delta"] == 5


def run_cli(*args, cwd=ROOT, monkeypatch=None):
    if monkeypatch:
        monkeypatch.setenv("PYTHONPATH", str(ROOT))
    return subprocess.run([sys.executable, "-m", "deployguard.cli", *args],
                          cwd=cwd, capture_output=True, text=True)


def test_local_cli_reports_and_exit_codes(tmp_path):
    target = tmp_path / "report.json"
    result = run_cli("validate", "samples/security.json", "--baseline", "samples/valid.yaml",
                     "--output", str(target))
    assert result.returncode == 1, result.stderr
    report = json.loads(target.read_text())
    assert report["comparison"]["score_delta"] == -95
    assert len(report["comparison"]["new"]) == 5
    assert "password123" not in target.read_text()
    result = run_cli("validate", "samples/warnings.json")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["status"] == "PASS WITH WARNINGS"
    assert run_cli("validate", "missing-file.json").returncode == 2


def test_git_gate_validates_changed_blobs_and_preserves_failure_report(tmp_path, monkeypatch):
    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path, check=True,
                              capture_output=True, text=True).stdout.strip()

    def commit(message):
        git("add", ".")
        git("-c", "user.name=DeployGuard", "-c", "user.email=test@example.test",
            "-c", "commit.gpgsign=false", "commit", "-m", message)
        return git("rev-parse", "HEAD")

    git("init")
    configs = tmp_path / "configs"
    configs.mkdir()
    sample = ROOT / "samples"
    current = configs / "app config.json"
    retired = configs / "retired.yml"
    shutil.copyfile(sample / "valid.json", current)
    shutil.copyfile(sample / "warnings.json", retired)
    base = commit("Baseline")

    shutil.copyfile(sample / "security.json", current)
    retired.unlink()
    shutil.copyfile(sample / "valid.yaml", configs / "added.yaml")
    shutil.copyfile(sample / "mixed.json", tmp_path / "unrelated.json")
    bad = commit("Change configuration")
    shutil.copyfile(sample / "valid.json", current)  # Worktree differs from the committed input.

    target = tmp_path / "report.json"
    result = run_cli("gate", "--base", base, "--head", bad, "--output", str(target),
                     cwd=tmp_path, monkeypatch=monkeypatch)
    assert result.returncode == 1, result.stderr
    payload = target.read_text()
    assert "password123" not in payload
    report = json.loads(payload)
    assert report["summary"] == {"changed": 3, "validated": 2, "passed": 1, "warnings": 0, "failed": 1}
    files = {item["path"]: item for item in report["files"]}
    assert files["configs/app config.json"]["comparison"]["score_delta"] == -95
    assert files["configs/retired.yml"]["candidate"] is None
    assert files["configs/added.yaml"]["comparison"]["score_delta"] is None

    good = commit("Fix configuration")
    result = run_cli("gate", "--base", base, "--head", good, cwd=tmp_path, monkeypatch=monkeypatch)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["summary"]["failed"] == 0
    result = run_cli("gate", "--base", good, "--head", good, cwd=tmp_path, monkeypatch=monkeypatch)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["files"] == []
