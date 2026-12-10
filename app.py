import os
import streamlit as st
from dotenv import load_dotenv
from src.diff_fetcher import SAMPLE_PR_DIFF, fetch_github_pr_diff, extract_diff_stats
from src.agent_graph import run_autonomous_pr_review

load_dotenv()

st.set_page_config(
    page_title="PRGuard AI — Autonomous Multi-Agent PR Reviewer",
    page_icon="🛡️",
    layout="wide",
)


def get_api_key() -> str:
    try:
        if "GROQ_API_KEY" in st.secrets and st.secrets["GROQ_API_KEY"]:
            return st.secrets["GROQ_API_KEY"]
    except Exception:
        pass
    return os.getenv("GROQ_API_KEY", "")


st.title("🛡️ PRGuard AI — Autonomous Multi-Agent PR & Code Reviewer")
st.caption(
    "LangGraph Multi-Agent Pipeline (Bug Hunter -> Security Auditor -> Performance Optimizer -> Lead Reviewer) powered by Groq"
)

with st.sidebar:
    st.header("⚙️ Agent Pipeline Config")
    model_choice = st.selectbox(
        "Groq LLM Model",
        options=[
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "qwen/qwen3-32b",
        ],
        index=0,
    )
    st.markdown("---")
    st.subheader("🤖 Active LangGraph Nodes")
    st.markdown(
        "1. **🐞 Bug Hunter Agent** — Edge cases, null refs, division by zero\n"
        "2. **🔐 Security Auditor Agent** — OWASP, SQLi, hardcoded secrets\n"
        "3. **⚡ Performance Agent** — N+1 queries, connection leaks\n"
        "4. **🧠 Lead Reviewer Node** — Deduplication, risk score & merge verdict"
    )
    st.markdown("---")
    if st.button("📋 Load Vulnerable Sample PR Diff", use_container_width=True):
        st.session_state["diff_input"] = SAMPLE_PR_DIFF

if "diff_input" not in st.session_state:
    st.session_state["diff_input"] = SAMPLE_PR_DIFF

tab_diff, tab_url = st.tabs(["📝 Paste Git Diff", "🔗 Fetch Public GitHub PR URL"])

with tab_url:
    col_u1, col_u2 = st.columns([4, 1])
    with col_u1:
        pr_url = st.text_input(
            "Public GitHub Pull Request URL",
            placeholder="https://github.com/tiangolo/fastapi/pull/1234",
        )
    with col_u2:
        st.write("")
        st.write("")
        if st.button("Fetch Diff", use_container_width=True):
            if not pr_url.strip():
                st.warning("Please enter a valid GitHub Pull Request URL.")
            else:
                try:
                    with st.spinner("Fetching PR diff from GitHub API..."):
                        fetched = fetch_github_pr_diff(pr_url)
                        st.session_state["diff_input"] = fetched
                        st.success("PR diff loaded into editor below!")
                except Exception as e:
                    st.error(f"Failed to fetch PR: {e}")

with tab_diff:
    st.info("Tip: A sample Python FastAPI PR diff with hidden bugs, SQL injection, and N+1 queries is pre-loaded for instant testing.")

diff_text = st.text_area(
    "Unified Git Diff (`git diff`)",
    value=st.session_state["diff_input"],
    height=260,
    key="diff_editor",
)

stats = extract_diff_stats(diff_text)
m1, m2, m3 = st.columns(3)
m1.metric("Files Changed", stats["file_count"])
m2.metric("Lines Added (+)", stats["additions"])
m3.metric("Lines Removed (-)", stats["deletions"])

if st.button("🚀 Run Multi-Agent PR Review", type="primary", use_container_width=True):
    api_key = get_api_key()
    if not api_key:
        st.error("GROQ_API_KEY not found. Please set GROQ_API_KEY in Streamlit Secrets or your local .env file.")
    elif not diff_text.strip():
        st.warning("Please paste a git diff or fetch a GitHub PR first.")
    else:
        with st.status("Executing LangGraph Multi-Agent Review Workflow...", expanded=True) as status:
            st.write("🐞 **Bug Hunter Agent** inspecting runtime logic & edge cases...")
            st.write("🔐 **Security Auditor Agent** scanning for OWASP & secret leaks...")
            st.write("⚡ **Performance Optimizer Agent** checking queries & resource leaks...")
            st.write("🧠 **Lead Reviewer Node** synthesizing verdict & fix patches...")
            try:
                result = run_autonomous_pr_review(diff_text, model_choice, api_key)
                st.session_state["review_result"] = result
                status.update(label="Multi-Agent PR Review Complete!", state="complete", expanded=False)
            except Exception as e:
                status.update(label="Review Failed", state="error")
                st.error(f"Agent Execution Error: {e}")

if "review_result" in st.session_state:
    res = st.session_state["review_result"]
    st.markdown("---")
    st.subheader("📊 Executive PR Review Summary")

    verdict = res["verdict"]
    badge_color = "🔴" if verdict == "REQUEST_CHANGES" else ("🟡" if verdict == "COMMENT" else "🟢")

    c1, c2, c3 = st.columns(3)
    c1.metric("Merge Decision", f"{badge_color} {verdict}")
    c2.metric("PR Risk Score", f"{res['risk_score']} / 100")
    c3.metric("Total Issues Found", len(res["all_findings"]))

    st.info(f"**Lead Reviewer Summary:** {res['executive_summary']}")

    if res.get("pr_checklist"):
        with st.expander("✅ Author Pre-Merge Action Checklist", expanded=True):
            for item in res["pr_checklist"]:
                st.markdown(f"- [ ] {item}")

    st.subheader("🔍 Detailed Agent Findings & Suggested Fixes")
    if not res["all_findings"]:
        st.success("No bugs, security flaws, or performance bottlenecks detected! Clean PR.")
    else:
        filter_cat = st.radio(
            "Filter by Agent Category:",
            options=["All", "Bug", "Security", "Performance"],
            horizontal=True,
        )
        for idx, item in enumerate(res["all_findings"], start=1):
            if filter_cat != "All" and item["category"] != filter_cat:
                continue
            sev = item["severity"]
            sev_icon = "🚨" if sev == "CRITICAL" else ("⚠️" if sev == "HIGH" else ("🔶" if sev == "MEDIUM" else "ℹ️"))
            with st.expander(
                f"{sev_icon} [{sev}] [{item['category']}] {item['title']} — `{item['file_path']}`",
                expanded=(sev in ["CRITICAL", "HIGH"]),
            ):
                st.markdown(f"**Location Hint:** `{item['line_hint']}`")
                st.markdown(f"**Why this matters:** {item['explanation']}")
                st.markdown("**Suggested Fix:**")
                st.code(item["suggested_fix"], language="python")
