"""DeployGuard AI's local Streamlit entry point."""

import base64
import json
from collections import Counter
from pathlib import Path

import plotly.express as px
import streamlit as st

from deployguard.advice import explain, rule_guidance
from deployguard.comparison import compare_reports
from deployguard.history import recent, save, save_advice
from deployguard.scans import scan
from deployguard.validation import DEDUCTIONS, preview, result_for, suggested_config, validate

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
PAGES = ["Dashboard", "Validate Configuration", "Validation Results", "Compare Scans", "Scan History", "About"]
STATUS_COLORS = {"PASS": "#188254", "PASS WITH WARNINGS": "#c48529", "FAIL": "#ca555a"}
STATUS_STYLES = {"PASS": "pass", "PASS WITH WARNINGS": "warning", "FAIL": "fail"}
SEVERITY_COLORS = dict(zip(DEDUCTIONS, ("#bb4355", "#e17355", "#d69a38", "#5b839a")))
CHANGE_COLORS = {"New": "#d16059", "Resolved": "#188254", "Unchanged": "#647e8b"}


def navigate(destination):
    st.session_state.navigation = destination


def start_scan(filename, content):
    report, config = scan(filename, content)
    st.session_state.latest = save(report)
    st.session_state.config = config
    st.session_state.pop("review_corrections", None)


def sample_scan():
    sample = ROOT / "samples" / "security.json"
    start_scan("sample-security.json", sample.read_bytes())
    navigate("Validation Results")


def show_findings(issues):
    st.dataframe(
        [{key: finding[key] for key in ("severity", "title", "path", "rule_id")} for finding in issues],
        column_config={
            "severity": "Severity", "title": "Finding", "path": "Configuration path", "rule_id": "Rule",
        },
        hide_index=True,
        width="stretch",
    )
    for finding in issues:
        with st.expander(f'{finding["severity"]} · {finding["title"]} · {finding["path"]}'):
            st.text(finding["explanation"])
            st.markdown("**Recommended correction**")
            st.text(finding["correction"])


def report_overview(report):
    with st.container(border=True):
        info, badge = st.columns([4, 1])
        info.text(report["filename"])
        info.caption(f'Scan #{report["id"]} · {report["profile"]} · {report["scanned_at"][:10]} UTC')
        status = report["status"]
        badge.html(f'<span class="dg-status {STATUS_STYLES[status]}">{status}</span>')
        score, issue_count = st.columns(2)
        score.metric("Health score", f'{report["score"]}/100')
        issue_count.metric("Findings", report["issue_count"])
        st.progress(report["score"], text="Configuration health")


def download_report(report):
    st.download_button(
        "Download JSON report", json.dumps(report, indent=2),
        file_name=f'scan-{report["id"]}.json', mime="application/json", icon=":material/download:",
    )


def show_guidance(report):
    saved = report["advice"]
    advice = saved if "steps" in saved else rule_guidance(report)
    st.caption(f'{saved["source"]} · {advice["assessment"]}')
    if advice["profile_note"]:
        st.warning(advice["profile_note"], icon=":material/info:")
    st.write(advice["summary"])

    ai_summary = saved.get("ai_summary")
    if saved["source"] == "AI-generated" and "steps" not in saved:
        ai_summary = saved["summary"]
    if ai_summary:
        st.markdown("**AI summary**")
        st.text(ai_summary)

    if advice["steps"]:
        st.markdown("**Fix checklist · highest severity first**")
    for index, step in enumerate(advice["steps"], start=1):
        label = f'{index}. {step["severity"]} · {step["title"]} · {step["path"]}'
        with st.expander(label, expanded=index == 1):
            st.caption(f'Rule {step["rule_id"]}')
            st.markdown("**What happened**")
            st.text(step["explanation"])
            if step.get("impact"):
                st.markdown("**Why it matters**")
                st.text(step["impact"])
            st.markdown("**How to fix it**")
            st.text(step["correction"])


def show_report(report):
    report_overview(report)
    if report["issues"]:
        st.subheader("Findings")
        show_findings(report["issues"])
    elif report["status"] == "PASS":
        st.success("All checks passed.")
    if "advice" in report:
        with st.container(border=True):
            st.subheader("Scan guidance")
            show_guidance(report)
    download_report(report)


def history_table(scans):
    columns = ("id", "filename", "scanned_at", "status", "score", "issue_count")
    st.dataframe(
        [{key: record[key] for key in columns} for record in scans],
        column_config={
            "id": "Scan", "filename": "Configuration", "scanned_at": "Scanned at (UTC)",
            "status": "Outcome", "score": st.column_config.ProgressColumn("Health", min_value=0, max_value=100, format="%d"),
            "issue_count": "Findings",
        },
        hide_index=True,
        width="stretch",
    )


@st.cache_data(show_spinner=False)
def hero_image():
    encoded = base64.b64encode((ASSETS / "deployment-shield.webp").read_bytes()).decode("ascii")
    return "data:image/webp;base64," + encoded


def dashboard():
    st.html(f"""
        <div class="dg-hero">
            <img src="{hero_image()}" alt="" />
            <div>
                <span class="dg-kicker">DEPLOYMENT READINESS</span>
                <h1>Validation Dashboard</h1>
                <p>Check configuration files before release and see which issues need attention.</p>
            </div>
        </div>
    """)
    primary, demo, comparison, _ = st.columns([1.15, 1, 1, 0.8])
    primary.button("New validation", type="primary", icon=":material/upload_file:",
                   on_click=navigate, args=("Validate Configuration",), width="stretch")
    demo.button("Run sample scan", icon=":material/science:", on_click=sample_scan, width="stretch",
                help="Scan a synthetic configuration with production issues and save it to history.")
    comparison.button("Compare scans", icon=":material/compare_arrows:", on_click=navigate,
                      args=("Compare Scans",), width="stretch")

    scans = recent()
    counts = Counter(item["status"] for item in scans)
    average = f'{sum(item["score"] for item in scans) / len(scans):.1f}' if scans else "—"
    st.subheader("Scan overview")
    metrics = [
        ("Total scans", len(scans)), ("Passed", counts["PASS"]),
        ("Failed", counts["FAIL"]),
        ("With warnings", sum(bool(item["counts"]["Warning"]) for item in scans)),
        ("Average health", average),
    ]
    for column, (label, value) in zip(st.columns(len(metrics)), metrics):
        column.metric(label, value)
    if not scans:
        with st.container(border=True):
            st.subheader("No scans yet")
            st.write("Upload a JSON or YAML configuration, or run the sample to see findings and try a correction.")
            st.caption("Scan history and analytics populate after your first scan.")
        return

    blocked = [item for item in scans if item["status"] == "FAIL"]
    if blocked:
        with st.container(border=True, key="release_attention"):
            notice, action = st.columns([3, 1])
            count = len(blocked)
            notice.subheader(f"{count} blocked {'scan' if count == 1 else 'scans'}")
            notice.text(f'Latest blocked configuration · {blocked[0]["filename"]}')
            action.button("Review blocked scans", icon=":material/arrow_forward:", width="stretch",
                          on_click=show_blocked_history)

    st.subheader("Scan analytics")
    left, right = st.columns([1, 1.45])
    with left, st.container(border=True):
        st.markdown("**Validation outcomes**")
        outcomes = px.pie(
            names=list(STATUS_COLORS), values=[counts[status] for status in STATUS_COLORS],
            color=list(STATUS_COLORS), color_discrete_map=STATUS_COLORS, hole=0.68,
        )
        outcomes.add_annotation(text=str(len(scans)), x=0.5, y=0.5, showarrow=False, font_size=24)
        outcomes.update_layout(height=260, margin=dict(l=12, r=12, t=12, b=12),
                               legend=dict(orientation="h", x=0.5, xanchor="center", y=-0.05))
        st.plotly_chart(outcomes, width="stretch", config={"displayModeBar": False})
    with right, st.container(border=True):
        st.markdown("**Findings by severity**")
        levels = list(DEDUCTIONS)
        totals = [sum(record["counts"][level] for record in scans) for level in levels]
        severity = px.bar(x=levels, y=totals, color=levels, color_discrete_map=SEVERITY_COLORS,
                          labels={"x": "", "y": "Findings", "color": "Severity"})
        severity.update_layout(height=260, showlegend=False, margin=dict(l=12, r=12, t=12, b=12))
        severity.update_yaxes(rangemode="tozero", dtick=1 if max(totals) < 8 else None)
        st.plotly_chart(severity, width="stretch", config={"displayModeBar": False})

    with st.container(border=True):
        st.markdown("**Daily validation activity**")
        activity = sorted(Counter(item["scanned_at"][:10] for item in scans).items())
        trend = px.line(x=[day for day, _ in activity], y=[count for _, count in activity],
                        markers=True, labels={"x": "Date (UTC)", "y": "Scans"})
        trend.update_traces(line_color="#16734F", fill="tozeroy", fillcolor="rgba(22,115,79,0.11)")
        trend.update_layout(height=220, margin=dict(l=12, r=12, t=12, b=12))
        trend.update_xaxes(type="category")
        trend.update_yaxes(rangemode="tozero")
        st.plotly_chart(trend, width="stretch", config={"displayModeBar": False})
    heading, filter_column = st.columns([2, 1])
    heading.subheader("Recent scans")
    outcome = filter_column.selectbox("Recent scan outcome", ["All outcomes", *STATUS_COLORS],
                                     label_visibility="collapsed")
    visible = [item for item in scans if outcome == "All outcomes" or item["status"] == outcome][:8]
    if visible:
        history_table(visible)
    else:
        st.info("No recent scans match this outcome.")
    st.button("View scan history", icon=":material/history:", on_click=navigate, args=("Scan History",))


def show_blocked_history():
    st.session_state.history_outcomes = ["FAIL"]
    navigate("Scan History")


def compare_page():
    st.title("Compare Scans")
    st.caption("Review what a configuration change introduced, fixed, or left unresolved.")
    scans = recent()
    with st.container(border=True, key="comparison_controls"):
        source = st.radio("Comparison source", ["Saved scans", "Sample comparison"], horizontal=True)
        if source == "Saved scans":
            if len(scans) < 2:
                st.info("Save two scans to compare them, or choose Sample comparison to see how it works.")
                return
            records = {item["id"]: item for item in scans}
            ids = list(records)

            def scan_label(scan_id):
                return f'#{scan_id} · {records[scan_id]["filename"]}'

            before, after = st.columns(2)
            baseline_id = before.selectbox("Baseline scan", ids, index=1, format_func=scan_label)
            candidate_ids = [scan_id for scan_id in ids if scan_id != baseline_id]
            candidate_id = after.selectbox("Candidate scan", candidate_ids, format_func=scan_label)
            baseline, candidate = records[baseline_id], records[candidate_id]
        else:
            baseline, candidate = [
                scan(name, (ROOT / "samples" / name).read_bytes())[0]
                for name in ("security.json", "mixed.json")
            ]
            st.caption("Synthetic example · security.json → mixed.json")

    comparison = compare_reports(baseline, candidate)
    if candidate["status"] == "FAIL":
        st.error("Candidate blocked. Resolve its Critical and Error findings before release.", icon=":material/block:")
    elif candidate["status"] == "PASS WITH WARNINGS":
        st.warning("Candidate passes with warnings. Review the remaining findings.", icon=":material/warning:")
    else:
        st.success("Candidate passes validation.", icon=":material/check_circle:")

    metrics = st.columns(4)
    for column, label in zip(metrics, CHANGE_COLORS):
        column.metric(f"{label} findings", len(comparison[label.lower()]))
    metrics[-1].metric("Candidate health", f'{candidate["score"]}/100',
                       delta=f'{comparison["score_delta"]:+d} pts')

    findings_panel, score_panel = st.columns([1.6, 1])
    with findings_panel, st.container(border=True, key="comparison_findings"):
        st.subheader("Finding changes")
        category = st.radio("Finding changes", list(CHANGE_COLORS), horizontal=True, label_visibility="collapsed")
        findings = comparison[category.lower()]
        if findings:
            show_findings(findings)
        else:
            st.info(f"No {category.lower()} findings.")
    with score_panel, st.container(border=True):
        st.subheader("Health comparison")
        labels = ["Baseline", "Candidate"]
        chart = px.bar(x=labels, y=[baseline["score"], candidate["score"]], color=labels,
                       color_discrete_map={"Baseline": "#718d83", "Candidate": "#188254"},
                       labels={"x": "", "y": "Health score"}, text_auto=True)
        chart.update_layout(height=235, showlegend=False, margin=dict(l=12, r=12, t=12, b=12))
        chart.update_yaxes(range=[0, 108], tickvals=[0, 25, 50, 75, 100])
        st.plotly_chart(chart, width="stretch", config={"displayModeBar": False})
        st.caption(f'Baseline {baseline["status"]} → Candidate {candidate["status"]}')

    report = {"baseline": baseline, "candidate": candidate, "comparison": comparison}
    st.download_button("Download comparison", json.dumps(report, indent=2),
                       file_name="deployguard-comparison.json", mime="application/json", icon=":material/download:")


def upload_page():
    st.title("Validate Configuration")
    st.caption("Upload a configuration to check schema, settings, and production safeguards.")
    main, help_panel = st.columns([2.2, 1])
    with main, st.container(border=True):
        st.subheader("Configuration file")
        upload = st.file_uploader("Configuration file", type=["json", "yaml", "yml"],
                                  max_upload_size=1, label_visibility="collapsed")
        st.caption("JSON, YAML, or YML · Up to 256 KiB per configuration")
        if st.button("Run validation", type="primary", icon=":material/fact_check:", disabled=upload is None):
            start_scan(upload.name, upload.getvalue())
            st.success("Scan saved.")
    with help_panel, st.container(border=True):
        st.subheader("What gets checked")
        st.markdown("- Required fields, types, and value ranges\n- Production debug, logging, and TLS settings\n- Recognizable inline credentials")
    if st.session_state.get("latest"):
        st.subheader("Latest scan")
        report_overview(st.session_state.latest)
        st.button("Review full results", icon=":material/arrow_forward:",
                  on_click=navigate, args=("Validation Results",))


def results_page():
    st.title("Validation Results")
    report = st.session_state.get("latest")
    if not report:
        with st.container(border=True):
            st.info("Run a validation to see your findings.")
            st.button("New validation", type="primary", on_click=navigate, args=("Validate Configuration",))
        return

    report_overview(report)
    findings, guidance, corrections = st.tabs(["Findings", "AI guidance", "Configuration & corrections"])
    with guidance:
        with st.container(border=True):
            st.subheader("Explain this scan")
            st.caption("See what caused the result and get a prioritized checklist for fixing it.")
            if st.button("Explain findings", icon=":material/auto_awesome:"):
                with st.spinner("Preparing explanation…"):
                    report["advice"] = explain(report)
                    save_advice(report["id"], report["advice"])
            if "advice" in report:
                show_guidance(report)
    with findings:
        if report["issues"]:
            severity = st.multiselect("Filter findings by severity", list(DEDUCTIONS))
            visible = [item for item in report["issues"] if not severity or item["severity"] in severity]
            if visible:
                show_findings(visible)
            else:
                st.info("No findings match the selected severity.")
        else:
            st.success("All checks passed.")
        download_report(report)
    with corrections:
        config = st.session_state.get("config")
        if config is None:
            st.info("Fix the file format and scan it again to unlock configuration review.")
            return
        with st.expander("Uploaded configuration (redacted)"):
            st.json(preview(config))
        if report["issues"] and st.checkbox("Review suggested corrections", key="review_corrections"):
            draft = suggested_config(config)
            proposed = result_for(validate(draft))
            original, revised = st.columns(2)
            original.metric("Original health", f'{report["score"]}/100')
            revised.metric("Draft health", f'{proposed["score"]}/100')
            st.write(f'Original {report["status"]} ({report["score"]}/100) → '
                     f'Draft {proposed["status"]} ({proposed["score"]}/100)')
            if proposed["issues"]:
                show_findings(proposed["issues"])
            if draft == config:
                st.info("Apply the recommended corrections manually for this scan.")
            else:
                st.caption("Redacted draft preview. Revalidation used the complete draft in memory.")
                st.json(preview(draft, draft=True))
        elif not report["issues"]:
            st.caption("This configuration has no findings that require corrections.")


def history_page():
    st.title("Scan History")
    st.caption("Find past validations and download their reports.")
    scans = recent()
    if not scans:
        with st.container(border=True):
            st.info("No scans saved yet.")
            st.button("New validation", type="primary", on_click=navigate, args=("Validate Configuration",))
        return
    name, status = st.columns([2, 1])
    query = name.text_input("Search filenames", placeholder="e.g. config.yaml").strip().casefold()
    outcomes = status.multiselect("Filter by outcome", list(STATUS_COLORS), key="history_outcomes")
    matching = [item for item in scans if query in item["filename"].casefold()
                and (not outcomes or item["status"] in outcomes)]
    if not matching:
        st.info("No scans match these filters.")
        return
    st.caption(f"{len(matching)} of {len(scans)} scans")
    history_table(matching)
    if len(scans) >= 2:
        st.button("Compare saved scans", on_click=navigate, args=("Compare Scans",), icon=":material/compare_arrows:")
    lookup = {item["id"]: item for item in matching}
    selected = st.selectbox("Review scan", list(lookup), format_func=lambda item: f"Scan {item}")
    show_report(lookup[selected])


def about_page():
    st.title("About DeployGuard AI")
    st.caption("AI-Automated Validation of Customer Config & Deployments (OPF SIT)")
    left, right = st.columns(2)
    with left, st.container(border=True):
        st.subheader("Outcome and scoring")
        st.write("Critical and Error findings block validation. Warnings allow a pass with warnings. "
                 "Information findings provide context.")
        st.write("Scores start at 100. Critical, Error, and Warning findings deduct 25, 15, and 5 points. "
                 "The score floor is zero.")
    with right, st.container(border=True):
        st.subheader("Scan data and AI")
        st.write("The validator determines the outcome and score. Optional AI guidance receives rule descriptions, "
                 "the outcome, and score. Scan history is saved in local SQLite.")


st.set_page_config(page_title="DeployGuard AI", page_icon=":material/verified_user:", layout="wide")
st.html(ASSETS / "dashboard.css")
with st.sidebar:
    st.html("""
        <div class="dg-brand">
            <span class="dg-logo" aria-hidden="true">✓</span>
            <div><strong>DeployGuard AI</strong><small>Configuration validation</small></div>
        </div>
    """)
    page = st.radio("Navigation", PAGES, key="navigation", label_visibility="collapsed")
    st.divider()
    st.caption("Local workspace · SQLite history")

{
    "Dashboard": dashboard,
    "Validate Configuration": upload_page,
    "Validation Results": results_page,
    "Compare Scans": compare_page,
    "Scan History": history_page,
    "About": about_page,
}[page]()
