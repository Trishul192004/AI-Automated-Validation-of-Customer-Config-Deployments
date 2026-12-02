import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from deployguard.advice import explain
from deployguard.history import recent, save, save_advice
from deployguard.scans import scan
from deployguard.validation import MAX_BYTES, ConfigError, issue, parse_config, preview, result_for, suggested_config, validate


SAMPLES = Path(__file__).resolve().parents[1] / "samples"


@pytest.mark.parametrize(("name", "status", "score"), [
    ("valid.json", "PASS", 100),
    ("valid.yaml", "PASS", 100),
    ("missing.json", "FAIL", 85),
    ("invalid-values.json", "FAIL", 70),
    ("security.json", "FAIL", 5),
    ("malformed.yaml", "FAIL", 85),
    ("mixed.json", "FAIL", 80),
    ("warnings.json", "PASS WITH WARNINGS", 95),
])
def test_demo_inputs(name, status, score):
    report, _ = scan(name, (SAMPLES / name).read_bytes())
    assert (report["status"], report["score"]) == (status, score)


@pytest.mark.parametrize(("name", "data"), [
    ("a.json", b'{"'),
    ("a.json", b''),
    ("a.txt", b'{}'),
    ("a.yaml", b'a: &x test\nb: *x'),
    ("a.yaml", b'x: !!python/object:module.Type {}'),
    ("a.json", b'{"key": 1, "key": 2}'),
    ("a.json", b'[]'),
    ("a.json", b' ' * (MAX_BYTES + 1)),
    ("a.yml", b'date: 2025-01-01'),
    ("a.json", b'{"x": NaN}'),
])
def test_rejected_input(name, data):
    with pytest.raises(ConfigError):
        parse_config(name, data)


def test_boolean_is_not_valid_port():
    config = parse_config("valid.json", (SAMPLES / "valid.json").read_bytes())
    config["server"]["port"] = True
    assert any(item.rule_id == "TYPE" and item.path == "$.server.port" for item in validate(config))


def test_score_has_floor_and_warning_can_fail_with_error():
    result = result_for([issue("PROD_DEBUG")] * 5 + [issue("VERBOSE_LOG")])
    assert result["status"] == "FAIL"
    assert result["score"] == 0


def test_redaction_and_revalidation():
    content = (SAMPLES / "security.json").read_bytes()
    report, config = scan("security.json", content)
    assert "password123" not in json.dumps(report)
    assert "password123" not in json.dumps(preview(config))
    draft = suggested_config(config)
    assert result_for(validate(draft))["status"] == "PASS"
    assert config["database"]["password"] == "password123"
    assert draft["database"]["host"] == config["database"]["host"]


def test_custom_field_name_never_enters_report():
    config = {"custom-credential-value": "literal-password"}
    result = json.dumps(result_for(validate(config)))
    assert "custom-credential-value" not in result
    assert "literal-password" not in result
    assert "HARDCODED" in result


def test_history_persists_and_saves_advice(tmp_path):
    path = tmp_path / "scans.sqlite3"
    report, _ = scan("valid.json", (SAMPLES / "valid.json").read_bytes())
    saved = save(report, path)
    assert recent(path) == [saved]
    advice = {"source": "Rule-based fallback", "summary": "All checks passed."}
    save_advice(saved["id"], advice, path)
    assert recent(path)[0]["advice"] == advice


def test_provider_failure_falls_back(monkeypatch):
    monkeypatch.setenv("DEPLOYGUARD_AI_URL", "http://localhost:11434/v1/chat/completions")
    monkeypatch.setenv("DEPLOYGUARD_AI_MODEL", "example")
    provider = MagicMock(side_effect=TimeoutError)
    monkeypatch.setattr("deployguard.advice.urlopen", provider)
    assert explain(result_for([]))["source"] == "Rule-based fallback"
    provider.assert_called_once()


def test_provider_receives_curated_metadata_only(monkeypatch):
    monkeypatch.setenv("DEPLOYGUARD_AI_URL", "http://localhost:11434/v1/chat/completions")
    monkeypatch.setenv("DEPLOYGUARD_AI_MODEL", "example")
    monkeypatch.delenv("DEPLOYGUARD_AI_KEY", raising=False)
    provider = MagicMock()
    provider.return_value.__enter__.return_value.read.return_value = json.dumps({
        "choices": [{"message": {"content": "Enable TLS and replace inline passwords."}}],
    }).encode()
    monkeypatch.setattr("deployguard.advice.urlopen", provider)
    report, _ = scan("private-filename.json", (SAMPLES / "security.json").read_bytes())
    assert explain(report)["source"] == "AI-generated"
    request = provider.call_args.args[0]
    assert b"private-filename" not in request.data
    assert b"password123" not in request.data
    assert b"HARDCODED" in request.data


def test_travis_guidance_explains_profile_mismatch_and_missing_fields(monkeypatch):
    monkeypatch.delenv("DEPLOYGUARD_AI_URL", raising=False)
    report, _ = scan(".travis.yml", b"language: python")
    advice = explain(report)
    assert advice["source"] == "Rule-based fallback"
    assert "profile mismatch" in advice["profile_note"]
    assert "4 blocking findings" in advice["summary"]
    database = next(step for step in advice["steps"] if step["path"] == "$.database")
    assert "host, port, name, username, password, tls" in database["correction"]
    assert advice["steps"][-1]["severity"] == "Information"
