"""DeployGuard AI's local Streamlit entry point."""

import json
from collections import Counter

import plotly.express as px
import streamlit as st

from deployguard.advice import explain
from deployguard.history import recent, save, save_advice
from deployguard.scans import scan
from deployguard.validation import DEDUCTIONS, preview, result_for, suggested_config, validate

st.set_page_config(page_title="DeployGuard AI", page_icon="🛡️", layout="wide")
st.sidebar.title("DeployGuard AI")
page = st.sidebar.radio(
    "Navigation", ["Dashboard", "Validate Configuration", "Validation Results", "Scan History", "About"],
    key="navigation",
)


def show_report(report):
    st.text(report["filename"])
    st.caption(f'Application configuration · Scan {report["id"]} · {report["scanned_at"]}')
    status, score, issue_count = st.columns(3)
    status.metric("Status", report["status"])
    score.metric("Health score", f'{report["score"]}/100')
    issue_count.metric("Findings", report["issue_count"])
    if report["issues"]:
        st.dataframe(report["issues"], column_order=(
            "severity", "rule_id", "path", "title", "explanation", "correction", "status",
        ), hide_index=True, width="stretch")
    else:
        st.success("All checks passed.")
    if "advice" in report:
        st.subheader(report["advice"]["source"])
        st.text(report["advice"]["summary"])
    st.download_button("Download JSON report", json.dumps(report, indent=2),
                       file_name=f'scan-{report["id"]}.json', mime="application/json")


def history_table(scans):
    columns = ("id", "filename", "scanned_at", "status", "score", "issue_count")
    st.dataframe([{key: record[key] for key in columns} for record in scans],
                 hide_index=True, width="stretch")


def dashboard():
    st.title("Validation Dashboard")
    scans = recent()
    counts = Counter(item["status"] for item in scans)
    average = f'{sum(item["score"] for item in scans) / len(scans):.1f}' if scans else "—"
    metrics = [
        ("Total scans", len(scans)), ("Passed", counts["PASS"]),
        ("Failed", counts["FAIL"]),
        ("Scans with warnings", sum(bool(item["counts"]["Warning"]) for item in scans)),
        ("Average health score", average),
    ]
    for column, (label, value) in zip(st.columns(len(metrics)), metrics):
        column.metric(label, value)
    if not scans:
        st.info("Run a validation to populate the dashboard and scan history.")
        return
    left, right = st.columns(2)
    statuses = ["PASS", "PASS WITH WARNINGS", "FAIL"]
    palette = ["#21a987", "#e9a63a", "#e3666b"]
    left.plotly_chart(px.pie(names=statuses, values=[counts[status] for status in statuses],
                             title="Validation outcomes", hole=0.55,
                             color_discrete_sequence=palette), width="stretch")
    levels = list(DEDUCTIONS)
    right.plotly_chart(px.bar(x=levels,
                              y=[sum(record["counts"][level] for record in scans) for level in levels],
                              title="Findings by severity", labels={"x": "Severity", "y": "Findings"},
                              color_discrete_sequence=["#5689d6"]), width="stretch")
    activity = sorted(Counter(item["scanned_at"][:10] for item in scans).items())
    st.plotly_chart(px.line(x=[day for day, _ in activity], y=[count for _, count in activity],
                            title="Daily validation activity", markers=True,
                            labels={"x": "Date (UTC)", "y": "Scans"}), width="stretch")
    st.subheader("Recent scans")
    history_table(scans[:8])


if page == "Dashboard":
    dashboard()
elif page == "Validate Configuration":
    st.title("Validate Configuration")
    st.write("Upload a JSON, YAML or YML application configuration up to 256 KiB.")
    upload = st.file_uploader("Configuration file", type=["json", "yaml", "yml"], max_upload_size=1)
    if st.button("Run validation", type="primary", disabled=upload is None):
        report, config = scan(upload.name, upload.getvalue())
        st.session_state.latest = save(report)
        st.session_state.config = config
        st.success("Scan saved. Open Validation Results for findings and corrections.")
    if st.session_state.get("latest"):
        show_report(st.session_state.latest)
elif page == "Validation Results":
    st.title("Validation Results")
    report = st.session_state.get("latest")
    if report:
        if st.button("Explain findings"):
            with st.spinner("Preparing explanation…"):
                report["advice"] = explain(report)
                save_advice(report["id"], report["advice"])
        show_report(report)
        config = st.session_state.get("config")
        if config is not None:
            with st.expander("Uploaded configuration (redacted)"):
                st.json(preview(config))
            if report["issues"] and st.checkbox("Review suggested corrections"):
                draft = suggested_config(config)
                proposed = result_for(validate(draft))
                st.write(f'Original {report["status"]} ({report["score"]}/100) → '
                         f'Draft {proposed["status"]} ({proposed["score"]}/100)')
                if proposed["issues"]:
                    st.dataframe(proposed["issues"], hide_index=True, width="stretch")
                if draft == config:
                    st.info("Apply the recommended corrections manually for this scan.")
                else:
                    st.caption("Redacted draft preview. Revalidation used the complete draft in memory.")
                    st.json(preview(draft, draft=True))
    else:
        st.info("Run a scan to see the latest findings.")
elif page == "Scan History":
    st.title("Scan History")
    scans = recent()
    if scans:
        history_table(scans)
        lookup = {item["id"]: item for item in scans}
        selected = st.selectbox("Review scan", list(lookup), format_func=lambda item: f"Scan {item}")
        show_report(lookup[selected])
    else:
        st.info("No scans saved yet.")
else:
    st.title("About DeployGuard AI")
    st.write("AI-Automated Validation of Customer Config & Deployments (OPF SIT)")
    st.write("Check application settings for structural errors and configuration risks before deployment.")
    st.write("Critical and Error findings block validation. Warning findings allow a pass with warnings. "
             "Information findings provide context.")
    st.write("Scores start at 100. Critical, Error, and Warning findings deduct 25, 15, and 5 points. "
             "The score floor is zero.")
    st.write("AI explanations are optional. The validator determines the outcome and scores for all scans.")
