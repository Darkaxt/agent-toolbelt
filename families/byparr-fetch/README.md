# Byparr fetch

Read public web pages that answer plain fetches with 403/503 or a Cloudflare-style challenge, through a
self-hosted [Byparr](https://github.com/ThePhaseless/Byparr) (FlareSolverr-compatible) service, before an
agent falls back to driving a browser.

One canonical skill works with Claude, Codex/GPT and Gemini (agy):

`codex/skills/byparr-fetch`

Copy that folder to `~/.claude/skills/byparr-fetch`, `~/.agents/skills/byparr-fetch` and
`~/.codex/skills/byparr-fetch`, and set `BYPARR_URL` to the service's base URL in the user environment.
The script uses only the Python standard library, refuses private and tailnet targets, and never saves the
solver's cookies. Tests: `tests/test_byparr_fetch.py`.
