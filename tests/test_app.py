from io import BytesIO
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def test_upload_results_dashboard_and_history(tmp_path, monkeypatch):
    monkeypatch.setenv("DEPLOYGUARD_DB", str(tmp_path / "scans.sqlite3"))
    monkeypatch.delenv("DEPLOYGUARD_AI_URL", raising=False)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    assert not app.exception
    assert app.metric[0].value == "0"

    def upload_sample(name):
        uploaded = BytesIO((ROOT / "samples" / name).read_bytes())
        uploaded.name = name
        monkeypatch.setattr("streamlit.file_uploader", lambda *args, **kwargs: uploaded)
        app.run()
        app.button[0].click().run()
        assert not app.exception

    app.radio[0].set_value("Validate Configuration").run()
    for name in ("valid.yaml", "valid.json", "malformed.yaml"):
        upload_sample(name)
    assert app.metric[0].value == "85/100"

    upload_sample("security.json")
    app.radio[0].set_value("Validation Results").run()
    app.button[0].click().run()
    assert any("5/100" in caption.value and "Rule-based fallback" in caption.value for caption in app.caption)
    assert any("Why it matters" in item.value for item in app.markdown)
    app.checkbox[0].check().run()
    assert not app.exception
    assert any("Draft PASS (100/100)" in item.value for item in app.markdown)
    assert app.get("download_button")

    app.radio[0].set_value("Dashboard").run()
    assert not app.exception
    assert app.metric[0].value == "4"
    assert len(app.get("plotly_chart")) == 3
    next(button for button in app.button if button.label == "Review blocked scans").click().run()
    assert app.radio(key="navigation").value == "Scan History"
    assert app.multiselect(key="history_outcomes").value == ["FAIL"]
    assert len(app.selectbox[0].options) == 2

    restarted = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    restarted.radio[0].set_value("Scan History").run()
    assert not restarted.exception
    assert len(restarted.selectbox[0].options) == 4
    assert restarted.get("download_button")
    restarted.radio[0].set_value("Compare Scans").run()
    assert restarted.metric[3].value == "5/100"
    assert not restarted.exception
    assert restarted.get("download_button")


def test_dashboard_sample_and_history_filters(tmp_path, monkeypatch):
    monkeypatch.setenv("DEPLOYGUARD_DB", str(tmp_path / "scans.sqlite3"))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    app.button[1].click().run()
    assert not app.exception
    assert app.radio[0].value == "Validation Results"
    assert app.metric[0].value == "5/100"
    assert app.text[0].value == "sample-security.json"

    app.radio[0].set_value("Scan History").run()
    app.text_input[0].set_value("missing-file").run()
    assert app.info[0].value == "No scans match these filters."
    app.text_input[0].set_value("SAMPLE").run()
    app.multiselect[0].set_value(["FAIL"]).run()
    assert len(app.selectbox[0].options) == 1
    assert not app.exception


def test_compare_sample_interaction(tmp_path, monkeypatch):
    monkeypatch.setenv("DEPLOYGUARD_DB", str(tmp_path / "scans.sqlite3"))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    app.button[2].click().run()
    assert app.radio(key="navigation").value == "Compare Scans"
    next(radio for radio in app.radio if radio.label == "Comparison source").set_value("Sample comparison").run()
    assert not app.exception
    assert [item.value for item in app.metric] == ["2", "5", "0", "80/100"]
    assert app.get("download_button")
