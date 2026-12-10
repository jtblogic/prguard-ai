import re
import requests


SAMPLE_PR_DIFF = """diff --git a/app/api/orders.py b/app/api/orders.py
index 3a1b2c4..9f8e7d6 100644
--- a/app/api/orders.py
+++ b/app/api/orders.py
@@ -14,18 +14,32 @@ from fastapi import APIRouter, Depends, HTTPException
 from db import get_db_connection
 
 router = APIRouter()
+STRIPE_SECRET = "STRIPE_DUMMY_KEY_PLACEHOLDER_12345"
 
 @router.get("/orders/{user_id}")
-def get_user_orders(user_id: int):
+def get_user_orders(user_id: str, status_filter: str = ""):
     conn = get_db_connection()
     cursor = conn.cursor()
-    cursor.execute("SELECT * FROM orders WHERE user_id = ?", (user_id,))
-    return cursor.fetchall()
+    query = f"SELECT * FROM orders WHERE user_id = '{user_id}'"
+    if status_filter:
+        query += f" AND status = '{status_filter}'"
+    cursor.execute(query)
+    orders = cursor.fetchall()
+
+    enriched = []
+    for order in orders:
+        cursor.execute(f"SELECT * FROM order_items WHERE order_id = {order[0]}")
+        items = cursor.fetchall()
+        total = sum(item[3] / item[4] for item in items)
+        enriched.append({"order": order, "items": items, "avg_price": total})
+
+    return enriched
"""


def fetch_github_pr_diff(pr_url: str) -> str:
    """Fetches raw unified diff from a public GitHub Pull Request URL."""
    match = re.match(r"^https?://github\.com/([^/]+)/([^/]+)/pull/(\d+)", pr_url.strip())
    if not match:
        raise ValueError("Invalid GitHub PR URL. Expected format: https://github.com/owner/repo/pull/123")

    owner, repo, pr_number = match.groups()
    api_url = f"https://api.github.com/repos/{owner}/{repo}/pulls/{pr_number}"
    headers = {
        "Accept": "application/vnd.github.v3.diff",
        "User-Agent": "PRGuard-AI-Reviewer"
    }
    resp = requests.get(api_url, headers=headers, timeout=15)
    if resp.status_code == 404:
        raise ValueError("Pull Request not found or repository is private.")
    if resp.status_code == 403:
        raise ValueError("GitHub API rate limit exceeded. Paste the raw git diff directly instead.")
    resp.raise_for_status()
    return resp.text


def extract_diff_stats(diff_text: str) -> dict:
    """Parses basic file and line addition/deletion statistics from unified diff."""
    files = []
    additions = 0
    deletions = 0
    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            files.append(line[6:].strip())
        elif line.startswith("+") and not line.startswith("+++"):
            additions += 1
        elif line.startswith("-") and not line.startswith("---"):
            deletions += 1
    return {
        "files": files if files else ["snippet.diff"],
        "file_count": len(files) if files else 1,
        "additions": additions,
        "deletions": deletions,
    }
