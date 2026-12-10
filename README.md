# 🛡️ PRGuard AI — Autonomous Multi-Agent PR & Code Reviewer (LangGraph + Groq)

**PRGuard AI** is an autonomous multi-agent Pull Request review system built with **LangGraph**, **Groq LLMs**, and **Streamlit**. Paste any GitHub PR URL or unified `git diff`, and a specialized 4-node agent workflow inspects your changes for **logic bugs**, **OWASP security vulnerabilities**, and **performance optimizations**, then compiles an executive review decision (`APPROVE`, `REQUEST_CHANGES`, or `COMMENT`).

## 🏗️ Multi-Agent Architecture (LangGraph)
1. **Diff Parser & Context Node:** Validates and cleans unified diffs, extracts modified files/lines, or fetches live diffs directly from public GitHub Pull Request URLs.
2. **Bug Hunter Agent:** Detects edge-case crashes, null/None dereferences, race conditions, and broken error handling.
3. **Security Auditor Agent:** Scans for SQL injection, hardcoded secrets, XSS, SSRF, and insecure deserialization.
4. **Performance & Clean-Code Optimizer Agent:** Flags `N+1` queries, redundant loops, memory leaks, and maintainability issues.
5. **Lead Reviewer Synthesizer Node:** Deduplicates findings, assigns severity scores (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`), and generates inline fix suggestions + final merge verdict.

## 🚀 Deploy Free on Streamlit Community Cloud
1. Upload these files (`app.py`, `requirements.txt`, `src/`) to a public GitHub repository.
2. Go to [share.streamlit.io](https://share.streamlit.io/) and click **New app**.
3. Select your repository, branch (`main`), and main file (`app.py`).
4. Open **Advanced settings -> Secrets** and add:
   ```toml
   GROQ_API_KEY = "gsk_your_free_groq_api_key"
   ```
5. Click **Deploy**.
