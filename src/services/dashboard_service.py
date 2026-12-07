import html
import json
from typing import Any

from IPython.display import HTML, display


def render_hr_dashboard(
    llm_result: dict[str, Any],
    rule_result: dict[str, Any],
) -> None:
    # -----------------------------
    # Helpers
    # -----------------------------
    def esc(value: Any) -> str:
        return html.escape(str(value if value is not None else "—"))

    def score_color(score: float | None) -> str:
        if score is None:
            return "#94a3b8"
        if score >= 75:
            return "#16a34a"
        if score >= 50:
            return "#d97706"
        return "#dc2626"

    def score_badge(score: float | None) -> str:
        color = score_color(score)
        return f"""
        <span style="
            background:{color}18;
            color:{color};
            padding:5px 10px;
            border-radius:20px;
            font-weight:700;
            font-size:13px;">
            {score if score is not None else "N/A"}%
        </span>
        """

    def progress_bar(score: float | None) -> str:
        score = max(0, min(100, float(score or 0)))
        color = score_color(score)
        return f"""
        <div style="background:#e2e8f0;height:8px;border-radius:10px;
                    overflow:hidden;margin-top:8px;">
            <div style="width:{score}%;background:{color};
                        height:100%;border-radius:10px;"></div>
        </div>
        """

    def section_title(title: str, subtitle: str | None = None) -> str:
        sub = f'<div style="color:#64748b;font-size:12px;margin-top:4px">{esc(subtitle)}</div>' if subtitle else ""
        return f"""
        <div style="margin:30px 0 15px;">
            <div style="font-size:19px;font-weight:750;color:#172554">{esc(title)}</div>
            {sub}
        </div>
        """

    def card(content: str, width: str = "auto") -> str:
        return f"""
        <div style="
            background:white;
            border:1px solid #e2e8f0;
            border-radius:13px;
            padding:18px;
            min-width:0;
            flex:1;
            width:{width};
            box-sizing:border-box;">
            {content}
        </div>
        """

    def metric_card(
        title: str,
        value: Any,
        description: str = "",
        color: str = "#1e3a8a",
    ) -> str:
        return card(f"""
            <div style="font-size:12px;color:#64748b;font-weight:600">{esc(title)}</div>
            <div style="font-size:29px;font-weight:800;color:{color};margin:7px 0">{esc(value)}</div>
            <div style="font-size:12px;color:#64748b">{esc(description)}</div>
        """)

    def status_style(status: str) -> str:
        styles = {
            "found": ("#dcfce7", "#166534", "Found"),
            "not_found": ("#fee2e2", "#991b1b", "Not Found"),
            "met": ("#dcfce7", "#166534", "Met"),
            "not_met": ("#fee2e2", "#991b1b", "Not Met"),
            "not_provided": ("#f1f5f9", "#475569", "Not Provided"),
            "near_miss": ("#fef3c7", "#92400e", "Near Miss"),
        }
        bg, fg, label = styles.get(
            status, ("#f1f5f9", "#475569", str(status).replace("_", " ").title())
        )
        return f'<span style="background:{bg};color:{fg};padding:4px 9px;border-radius:20px;font-size:11px;font-weight:700">{esc(label)}</span>'

    # -----------------------------
    # Candidate information
    # -----------------------------
    candidate = rule_result.get("candidate", {})
    name = candidate.get("full_name", "Candidate")
    email = candidate.get("email", "—")

    llm_score = llm_result.get("overall_score")
    rule_score = rule_result.get("scores", {}).get("final")

    llm_recommendation = llm_result.get("recommendation", "—")
    
    # -----------------------------
    # Dashboard header
    # -----------------------------
    output = f"""
    <div style="
        font-family:Arial,sans-serif;
        background:#f8fafc;
        padding:25px;
        border-radius:18px;
        color:#1e293b;
        max-width:1200px;
        margin:auto;">

        <div style="display:flex;justify-content:space-between;
                    align-items:center;flex-wrap:wrap;gap:15px;">
            <div>
                <div style="font-size:25px;font-weight:800;color:#172554">
                    Candidate Evaluation
                </div>
                <div style="font-size:13px;color:#64748b;margin-top:6px">
                    HR Recruitment Dashboard
                </div>
            </div>
            <div style="background:#e0e7ff;color:#3730a3;
                        padding:8px 14px;border-radius:20px;
                        font-size:12px;font-weight:700">
                ATS Evaluation Report
            </div>
        </div>

        <div style="background:white;border:1px solid #e2e8f0;
                    padding:20px;border-radius:13px;margin-top:22px;">
            <div style="font-size:20px;font-weight:750;color:#172554">{esc(name)}</div>
            <div style="font-size:13px;color:#64748b;margin-top:5px">{esc(email)}</div>
            <div style="margin-top:12px">
                {score_badge(llm_score)} 
                <span style="margin-left:6px;font-size:12px;color:#64748b">
                    LLM Recommendation: {esc(llm_recommendation.replace("_", " ").title() if isinstance(llm_recommendation, str) else llm_recommendation)}
                </span>
            </div>
        </div>
    """

    # -----------------------------
    # Overall score comparison
    # -----------------------------
    output += section_title("Overall Evaluation", "Comparison between the two matching engines")

    output += '<div style="display:flex;gap:14px;flex-wrap:wrap">'
    output += metric_card("LLM Matcher", f"{llm_score}%", "Semantic evaluation", score_color(llm_score))
    output += metric_card("Rule-Based ATS", f"{rule_score}%", "Structured criteria and skill matching", score_color(rule_score))
    
    difference = round(llm_score - rule_score, 1) if llm_score is not None and rule_score is not None else "—"
    output += metric_card("Score Difference", f"{difference} points", "LLM score minus Rule-Based score", "#4338ca")
    output += '</div>'

    # -----------------------------
    # LLM score breakdown
    # -----------------------------
    output += section_title("LLM Evaluation", "Qualitative assessment of candidate experience and capabilities")

    llm_scores = llm_result.get("scores", {})
    output += '<div style="display:flex;gap:14px;flex-wrap:wrap">'

    for key, label in [
        ("requirements", "Requirements"),
        ("responsibilities", "Responsibilities"),
        ("job_description", "Job Description")
    ]:
        value = llm_scores.get(key, 0)
        content = f"""
            <div style="display:flex;justify-content:space-between;align-items:center">
                <b style="font-size:14px">{label}</b>
                {score_badge(value)}
            </div>
            {progress_bar(value)}
        """
        output += card(content)

    output += '</div>'

    # LLM assessment summaries
    for key, label in [
        ("requirements_assessment", "Requirements Assessment"),
        ("responsibilities_assessment", "Responsibilities Assessment"),
        ("job_description_assessment", "Job Description Assessment")
    ]:
        assessment = llm_result.get(key, {})
        output += card(f"""
            <div style="font-weight:700;color:#1e3a8a;margin-bottom:8px">{label}</div>
            <div style="font-size:13px;line-height:1.7;color:#475569">
                {esc(assessment.get("summary", "—"))}
            </div>
        """)

    # -----------------------------
    # Rule-based score breakdown
    # -----------------------------
    output += section_title("Rule-Based ATS Evaluation", "Structured matching results")

    scores = rule_result.get("scores", {})

    score_groups = [
        ("required", "Required Criteria"),
        ("preferred", "Preferred Criteria"),
        ("field_required", "Required Fields"),
        ("field_preferred", "Preferred Fields"),
        ("skill_required", "Required Skills"),
        ("skill_preferred", "Preferred Skills")
    ]

    output += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px">'

    for key, label in score_groups:
        item = scores.get(key, {})
        score = item.get("score", 0)
        if key.startswith("skill_"):
            met = item.get("found", 0)
            total = item.get("total", 0)
        else:
            met = item.get("met", 0)
            total = item.get("total", 0)

        output += card(f"""
            <div style="font-size:12px;color:#64748b">{label}</div>
            <div style="font-size:25px;font-weight:800;color:{score_color(score)};margin:8px 0">
                {score}%
            </div>
            <div style="font-size:12px;color:#64748b">{met} / {total} matched</div>
            {progress_bar(score)}
        """)

    output += '</div>'

    # -----------------------------
    # Strengths and weaknesses
    # -----------------------------
    output += section_title("Candidate Profile", "Key observations from the LLM evaluation")

    output += '<div style="display:flex;gap:14px;flex-wrap:wrap">'

    strengths = llm_result.get("strengths", [])
    weaknesses = llm_result.get("weaknesses", [])

    for title, items, color, bg in [
        ("Strengths", strengths, "#166534", "#f0fdf4"),
        ("Weaknesses", weaknesses, "#991b1b", "#fef2f2")
    ]:
        rows = "".join(
            f'<li style="margin:8px 0;line-height:1.5">{esc(item)}</li>'
            for item in items
        )
        output += card(f"""
            <div style="font-weight:750;color:{color};margin-bottom:10px">{title}</div>
            <ul style="padding-left:20px;margin:0;font-size:13px;color:#475569">
                {rows or "<li>None provided</li>"}
            </ul>
        """)
        output = output.replace(
            f'<div style="background:white;border:1px solid #e2e8f0;border-radius:13px;padding:18px;min-width:0;flex:1;width:auto;box-sizing:border-box;">',
            f'<div style="background:{bg};border:1px solid #e2e8f0;border-radius:13px;padding:18px;min-width:0;flex:1;width:auto;box-sizing:border-box;">',
            1
        )

    output += '</div>'

    # -----------------------------
    # Skill comparison table
    # -----------------------------
    output += section_title("Skill Assessment", "LLM and Rule-Based skill detection")

    llm_skills = {
        item.get("skill"): item
        for item in llm_result.get("skill_reviews", [])
    }

    rule_skills = {
        item.get("skill"): item
        for item in rule_result.get("skill_evidence", [])
    }

    all_skills = list(dict.fromkeys(list(rule_skills) + list(llm_skills)))

    rows = ""
    for skill in all_skills:
        llm_item = llm_skills.get(skill, {})
        rule_item = rule_skills.get(skill, {})

        llm_status = llm_item.get("status", "not_provided")
        rule_status = rule_item.get("status", "not_provided")

        required = llm_item.get("required", rule_item.get("required", False))
        evidence = rule_item.get("evidence") or llm_item.get("evidence") or "—"

        rows += f"""
        <tr>
            <td style="font-weight:650">{esc(skill)}</td>
            <td>{'Required' if required else 'Preferred'}</td>
            <td>{status_style(llm_status)}</td>
            <td>{status_style(rule_status)}</td>
            <td style="font-size:12px;color:#64748b;max-width:300px">{esc(evidence)}</td>
        </tr>
        """

    output += f"""
    <div style="overflow-x:auto;background:white;border:1px solid #e2e8f0;border-radius:12px">
        <table style="width:100%;border-collapse:collapse;font-size:12px;text-align:left">
            <thead style="background:#eff6ff;color:#1e3a8a">
                <tr>
                    <th style="padding:13px">Skill</th>
                    <th style="padding:13px">Priority</th>
                    <th style="padding:13px">LLM Matcher</th>
                    <th style="padding:13px">Rule-Based ATS</th>
                    <th style="padding:13px">Evidence</th>
                </tr>
            </thead>
            <tbody>
                {rows}
            </tbody>
        </table>
    </div>
    """

    # -----------------------------
    # Missing information
    # -----------------------------
    output += section_title("Missing Information", "Information not explicitly documented in the CV")

    missing_info = llm_result.get("missing_information", [])
    missing_rows = "".join(
        f'<li style="padding:7px 0;border-bottom:1px solid #f1f5f9">{esc(item)}</li>'
        for item in missing_info
    )

    output += card(f"""
        <ul style="padding-left:20px;margin:0;font-size:13px;color:#475569">
            {missing_rows or "<li>No missing information reported.</li>"}
        </ul>
    """)

    # -----------------------------
    # Rule-based warnings
    # -----------------------------
    output += section_title("ATS Warnings", "Criteria that need HR attention")

    warnings = rule_result.get("warnings", [])
    warning_rows = "".join(
        f"""
        <div style="padding:10px 12px;margin:7px 0;background:#fff7ed;
                    border-left:3px solid #f59e0b;border-radius:5px;
                    font-size:12px;color:#92400e">
            {esc(warning)}
        </div>
        """
        for warning in warnings
    )

    output += card(warning_rows or "No warnings reported.")

    # -----------------------------
    # Footer
    # -----------------------------
    output += """
        <div style="text-align:center;color:#94a3b8;font-size:11px;margin-top:30px">
            FlowWise ATS • Candidate Evaluation Report
        </div>
    </div>
    """

    display(HTML(output))
