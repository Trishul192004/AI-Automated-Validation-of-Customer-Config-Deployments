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
    assert app.metric[0].value == "FAIL"

    upload_sample("security.json")
    app.radio[0].set_value("Validation Results").run()
    app.button[0].click().run()
    app.checkbox[0].check().run()
    assert not app.exception
    assert any("Draft PASS (100/100)" in item.value for item in app.markdown)
    assert app.get("download_button")

    app.radio[0].set_value("Dashboard").run()
    assert not app.exception
    assert app.metric[0].value == "4"
    assert len(app.get("plotly_chart")) == 3

    restarted = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    restarted.radio[0].set_value("Scan History").run()
    assert not restarted.exception
    assert len(restarted.selectbox[0].options) == 4
    assert restarted.get("download_button")
