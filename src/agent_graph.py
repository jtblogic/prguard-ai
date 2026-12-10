import json
from typing import TypedDict, List, Literal
from groq import Groq
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, END


class Finding(BaseModel):
    category: str = Field(description="Category of finding")
    severity: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"] = Field(description="Severity level")
    file_path: str = Field(description="Affected file path from diff")
    line_hint: str = Field(description="Approximate line or code snippet reference")
    title: str = Field(description="Short title of the issue")
    explanation: str = Field(description="Clear technical explanation of why this is a risk")
    suggested_fix: str = Field(description="Concrete corrected code snippet")


class AgentFindingsResponse(BaseModel):
    findings: List[Finding] = Field(default_factory=list)


class FinalSynthesisResponse(BaseModel):
    verdict: Literal["APPROVE", "REQUEST_CHANGES", "COMMENT"]
    risk_score: int = Field(ge=0, le=100, description="Overall PR risk score from 0 (safe) to 100 (critical)")
    executive_summary: str
    pr_checklist: List[str]


class ReviewState(TypedDict):
    diff_text: str
    model_name: str
    api_key: str
    bug_findings: List[dict]
    security_findings: List[dict]
    perf_findings: List[dict]
    all_findings: List[dict]
    verdict: str
    risk_score: int
    executive_summary: str
    pr_checklist: List[str]


def _call_groq_json(api_key: str, model_name: str, system_prompt: str, user_prompt: str) -> dict:
    client = Groq(api_key=api_key)
    completion = client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )
    raw = completion.choices[0].message.content or "{}"
    return json.loads(raw)


def bug_hunter_node(state: ReviewState) -> dict:
    system_prompt = (
        "You are an expert Senior Staff Software Engineer acting as the Bug Hunter Agent in a PR review pipeline. "
        "Analyze ONLY the added/modified code (+ lines) in the unified diff for logic bugs, edge-case crashes, "
        "division by zero, null/None handling errors, type mismatches, and unhandled exceptions. "
        "Return strict JSON matching: "
        '{"findings": [{"category": "Bug", "severity": "CRITICAL|HIGH|MEDIUM|LOW", "file_path": "...", '
        '"line_hint": "...", "title": "...", "explanation": "...", "suggested_fix": "..."}]}'
    )
    data = _call_groq_json(
        state["api_key"],
        state["model_name"],
        system_prompt,
        f"Review this PR diff for logic and runtime bugs:\n\n```diff\n{state['diff_text'][:14000]}\n```",
    )
    parsed = AgentFindingsResponse.model_validate(data)
    return {"bug_findings": [f.model_dump() for f in parsed.findings]}


def security_auditor_node(state: ReviewState) -> dict:
    system_prompt = (
        "You are an Application Security (AppSec) Auditor Agent reviewing a Pull Request diff. "
        "Inspect ONLY the code changes for OWASP Top 10 flaws: SQL/Command injection, hardcoded API keys/secrets, "
        "broken access control/IDOR, XSS, SSRF, and unsafe deserialization. "
        "Return strict JSON matching: "
        '{"findings": [{"category": "Security", "severity": "CRITICAL|HIGH|MEDIUM|LOW", "file_path": "...", '
        '"line_hint": "...", "title": "...", "explanation": "...", "suggested_fix": "..."}]}'
    )
    data = _call_groq_json(
        state["api_key"],
        state["model_name"],
        system_prompt,
        f"Audit this PR diff for security vulnerabilities:\n\n```diff\n{state['diff_text'][:14000]}\n```",
    )
    parsed = AgentFindingsResponse.model_validate(data)
    return {"security_findings": [f.model_dump() for f in parsed.findings]}


def performance_optimizer_node(state: ReviewState) -> dict:
    system_prompt = (
        "You are a Principal Performance & Clean-Code Architect Agent reviewing a Pull Request diff. "
        "Identify N+1 database queries inside loops, unclosed DB connections/resources, O(n^2) bottlenecks, "
        "blocking I/O, and poor maintainability. "
        "Return strict JSON matching: "
        '{"findings": [{"category": "Performance", "severity": "CRITICAL|HIGH|MEDIUM|LOW", "file_path": "...", '
        '"line_hint": "...", "title": "...", "explanation": "...", "suggested_fix": "..."}]}'
    )
    data = _call_groq_json(
        state["api_key"],
        state["model_name"],
        system_prompt,
        f"Analyze this PR diff for performance bottlenecks and resource leaks:\n\n```diff\n{state['diff_text'][:14000]}\n```",
    )
    parsed = AgentFindingsResponse.model_validate(data)
    return {"perf_findings": [f.model_dump() for f in parsed.findings]}


def lead_synthesizer_node(state: ReviewState) -> dict:
    combined = (
        state.get("bug_findings", [])
        + state.get("security_findings", [])
        + state.get("perf_findings", [])
    )
    severity_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    combined.sort(key=lambda x: severity_rank.get(x.get("severity", "LOW"), 4))

    system_prompt = (
        "You are the Lead Engineering Reviewer synthesizing outputs from 3 specialized review agents "
        "(Bug Hunter, Security Auditor, Performance Optimizer). "
        "Produce an executive PR verdict ('APPROVE', 'REQUEST_CHANGES', or 'COMMENT'), a risk_score (0-100), "
        "a crisp 2-3 sentence executive_summary, and a 3-5 item pr_checklist for the author before merge. "
        "Return strict JSON matching: "
        '{"verdict": "APPROVE|REQUEST_CHANGES|COMMENT", "risk_score": 85, "executive_summary": "...", "pr_checklist": ["..."]}'
    )
    data = _call_groq_json(
        state["api_key"],
        state["model_name"],
        system_prompt,
        f"Synthesize these multi-agent PR review findings:\n\n{json.dumps(combined, indent=2)}",
    )
    summary = FinalSynthesisResponse.model_validate(data)
    return {
        "all_findings": combined,
        "verdict": summary.verdict,
        "risk_score": summary.risk_score,
        "executive_summary": summary.executive_summary,
        "pr_checklist": summary.pr_checklist,
    }


def build_pr_review_graph():
    workflow = StateGraph(ReviewState)
    workflow.add_node("bug_hunter", bug_hunter_node)
    workflow.add_node("security_auditor", security_auditor_node)
    workflow.add_node("performance_optimizer", performance_optimizer_node)
    workflow.add_node("lead_synthesizer", lead_synthesizer_node)

    workflow.set_entry_point("bug_hunter")
    workflow.add_edge("bug_hunter", "security_auditor")
    workflow.add_edge("security_auditor", "performance_optimizer")
    workflow.add_edge("performance_optimizer", "lead_synthesizer")
    workflow.add_edge("lead_synthesizer", END)
    return workflow.compile()


def run_autonomous_pr_review(diff_text: str, model_name: str, api_key: str) -> ReviewState:
    graph = build_pr_review_graph()
    initial_state: ReviewState = {
        "diff_text": diff_text,
        "model_name": model_name,
        "api_key": api_key,
        "bug_findings": [],
        "security_findings": [],
        "perf_findings": [],
        "all_findings": [],
        "verdict": "COMMENT",
        "risk_score": 0,
        "executive_summary": "",
        "pr_checklist": [],
    }
    return graph.invoke(initial_state)
