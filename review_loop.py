"""A simple PR review loop: diff in, AI review comments out.

Usage:
    python review_loop.py path/to/change.diff
    git diff | python review_loop.py
    python review_loop.py            # reviews `git diff` in the current repo

Requires MISTRAL_API_KEY in the environment.
"""

import argparse
import json
import os
import re
import subprocess
import sys

from dotenv import load_dotenv
from mistralai.client import Mistral

load_dotenv()

MODEL = "mistral-small-latest"

# File-path keywords that mark a diff as touching a sensitive area.
SENSITIVE_PATH_KEYWORDS = [
    "auth", "login", "logout", "session", "password", "credential",
    "token", "jwt", "oauth", "sso",
    "payment", "billing", "stripe", "paypal", "checkout", "invoice",
    "card", "wallet", "subscription",
]

# Keywords in added/removed lines that mark a diff as touching a sensitive
# area even when the file path itself doesn't look sensitive.
SENSITIVE_CONTENT_KEYWORDS = [
    "password", "secret", "api_key", "apikey", "private_key",
    "credit_card", "card_number", "cvv", "ssn",
    "authenticate", "authorize", "permission",
]

REVIEW_SCHEMA = {
    "type": "object",
    "properties": {
        "comments": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "file": {"type": "string", "description": "File path the comment applies to"},
                    "line": {"type": ["integer", "null"], "description": "Line number in the new file, if known"},
                    "severity": {"type": "string", "enum": ["info", "warning", "critical"]},
                    "comment": {"type": "string", "description": "The review comment text"},
                },
                "required": ["file", "line", "severity", "comment"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["comments"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """You are an experienced code reviewer. You will be given a git diff.
Review it for bugs, security issues, unclear code, and missed edge cases.
Only comment on things that matter - skip style nitpicks and praise.
If the diff looks fine, return an empty comments list."""


def load_diff(diff_file: str | None) -> str:
    if diff_file:
        with open(diff_file, "r", encoding="utf-8") as f:
            return f.read()
    if not sys.stdin.isatty():
        data = sys.stdin.read()
        if data.strip():
            return data
    return subprocess.run(
        ["git", "diff"], capture_output=True, text=True, check=True
    ).stdout


def find_sensitive_matches(diff_text: str) -> list[str]:
    matches = set()

    for line in diff_text.splitlines():
        if line.startswith(("diff --git", "+++", "---")):
            lowered = line.lower()
            for keyword in SENSITIVE_PATH_KEYWORDS:
                if keyword in lowered:
                    matches.add(f"path contains '{keyword}'")
        elif line.startswith(("+", "-")) and not line.startswith(("+++", "---")):
            lowered = line.lower()
            for keyword in SENSITIVE_CONTENT_KEYWORDS:
                if keyword in lowered:
                    matches.add(f"changed line mentions '{keyword}'")

    return sorted(matches)


def get_ai_review(client: Mistral, diff_text: str) -> list[dict]:
    response = client.chat.complete(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Review this diff:\n\n{diff_text}"},
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "pr_review",
                "schema": REVIEW_SCHEMA,
                "strict": True,
            },
        },
    )

    text = response.choices[0].message.content
    return json.loads(text)["comments"]


def post_comments(comments: list[dict]) -> None:
    if not comments:
        print("No issues found - nothing to post.")
        return
    for c in comments:
        location = f"{c['file']}:{c['line']}" if c["line"] else c["file"]
        print(f"[{c['severity'].upper()}] {location} - {c['comment']}")


def flag_for_human_review(reasons: list[str]) -> None:
    print("Diff touches a sensitive area - flagged for human review instead of auto-posting.")
    for reason in reasons:
        print(f"  - {reason}")


def review(diff_text: str) -> None:
    if not diff_text.strip():
        print("Empty diff - nothing to review.")
        return

    sensitive_reasons = find_sensitive_matches(diff_text)
    if sensitive_reasons:
        flag_for_human_review(sensitive_reasons)
        return

    client = Mistral(api_key=os.environ.get("MISTRAL_API_KEY"))
    comments = get_ai_review(client, diff_text)
    post_comments(comments)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run an AI-powered PR review over a git diff.")
    parser.add_argument("diff_file", nargs="?", help="Path to a file containing a git diff (default: read from stdin or `git diff`)")
    args = parser.parse_args()

    diff_text = load_diff(args.diff_file)
    review(diff_text)


if __name__ == "__main__":
    main()
