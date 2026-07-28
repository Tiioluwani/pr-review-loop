# pr-review-loop

A simple PR review loop: diff in, AI review comments out.

The script reads a git diff, checks whether it touches a sensitive area of the codebase (auth, payments, secrets, etc.), and either flags it for human review or sends it to Mistral for an automated code review. Review comments are printed to the console with a file, line number, and severity.

## What it does

1. Loads a diff from a file, stdin, or the current repo's `git diff`.
2. Scans the diff for sensitive file paths (auth, session, payment, credential, etc.) and sensitive content (passwords, API keys, secrets, etc.).
3. If the diff touches a sensitive area, it is flagged for human review instead of being sent to the AI.
4. Otherwise, the diff is sent to Mistral with a system prompt asking it to review for bugs, security issues, unclear code, and missed edge cases.
5. Comments are printed in the format `[SEVERITY] file:line - comment`.

## Setup

1. Create and activate a virtual environment:

   ```
   python -m venv .venv
   .venv\Scripts\activate
   ```

2. Install dependencies:

   ```
   pip install -r requirements.txt
   ```

3. Create a `.env` file in the project root with your Mistral API key:

   ```
   MISTRAL_API_KEY=your-api-key-here
   ```

## Running it

Review a diff stored in a file:

```
python review_loop.py path/to/change.diff
```

Review a diff piped in from stdin:

```
git diff | python review_loop.py
```

Review the current uncommitted changes in the repo (no argument, no stdin):

```
python review_loop.py
```

A `sample.diff` file is included in the repo if you want to try the script without a real diff on hand:

```
python review_loop.py sample.diff
```
