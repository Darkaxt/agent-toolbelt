"""Fetch a public web page through the owner's Byparr service.

Byparr (a FlareSolverr-compatible solver) loads the page in a real browser and
passes Cloudflare-style challenges that make plain fetches return 403/503.
This script asks it for one GET, saves the HTML and a readable text version,
and prints a JSON summary. Cookies from the solver are never written out.

Standard library only. The endpoint comes from --endpoint or BYPARR_URL.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_OUTPUT_DIR = Path("E:/Temp/byparr-fetch")
SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "head"}
BLOCK_TAGS = {
    "address", "article", "aside", "blockquote", "br", "dd", "div", "dl", "dt", "figcaption",
    "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "li",
    "main", "nav", "ol", "p", "pre", "section", "table", "tbody", "td", "tfoot", "th",
    "thead", "tr", "ul",
}


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0
        self.title: str | None = None
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self._in_title = True
        if tag in SKIP_TAGS:
            self.skip_depth += 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in SKIP_TAGS:
            self.skip_depth = max(0, self.skip_depth - 1)
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title and self.title is None and data.strip():
            self.title = " ".join(data.split())
        if self.skip_depth == 0:
            self.parts.append(data)


def html_to_text(html: str) -> tuple[str, str | None]:
    parser = TextExtractor()
    parser.feed(html)
    parser.close()
    lines = [" ".join(line.split()) for line in "".join(parser.parts).splitlines()]
    text = "\n".join(line for line in lines if line)
    return (text + "\n" if text else ""), parser.title


def check_public_url(url: str) -> str | None:
    """Return a reason when the URL must not be sent to the solver."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return "Only absolute http(s) URLs are supported."
    host = parsed.hostname
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".ts.net")):
        return f"{host} is not a public host."
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(host, None)}
    except socket.gaierror:
        return None  # The solver resolves it; an unknown name fails there.
    for address in addresses:
        ip = ipaddress.ip_address(address.split("%")[0])
        if not ip.is_global:
            return f"{host} resolves to a non-public address ({ip})."
    return None


def safe_stem(url: str) -> str:
    parsed = urlparse(url)
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", f"{parsed.hostname}{parsed.path}").strip("-.")[:80]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{stem or 'page'}-{stamp}"


def emit(payload: dict, code: int) -> int:
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return code


def fetch(endpoint: str, url: str, max_timeout_ms: int) -> dict:
    body = json.dumps({"cmd": "request.get", "url": url, "maxTimeout": max_timeout_ms}).encode("utf-8")
    request = urllib.request.Request(
        endpoint.rstrip("/") + "/v1", data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=max_timeout_ms / 1000 + 30) as response:
        return json.loads(response.read().decode("utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", required=True, help="Public page to fetch.")
    parser.add_argument("--output-dir", default=None, help=f"Default {DEFAULT_OUTPUT_DIR}.")
    parser.add_argument("--endpoint", default=None, help="Byparr base URL; default BYPARR_URL.")
    parser.add_argument("--max-timeout-ms", type=int, default=60000)
    parser.add_argument("--allow-private", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    endpoint = args.endpoint or os.environ.get("BYPARR_URL")
    if not endpoint:
        return emit({"ok": False, "error": "No Byparr endpoint: set BYPARR_URL or pass --endpoint."}, 2)
    if not args.allow_private:
        reason = check_public_url(args.url)
        if reason:
            return emit({"ok": False, "url": args.url, "error": reason}, 2)

    started = time.monotonic()
    try:
        reply = fetch(endpoint, args.url, args.max_timeout_ms)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:300]
        return emit({"ok": False, "url": args.url, "error": f"Byparr answered HTTP {error.code}: {detail}"}, 1)
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        return emit({"ok": False, "url": args.url, "error": f"Byparr unreachable or invalid reply: {error}"}, 3)
    elapsed = round(time.monotonic() - started, 1)

    solution = reply.get("solution") or {}
    html = solution.get("response") or ""
    if reply.get("status") != "ok" or not html:
        return emit(
            {"ok": False, "url": args.url, "error": reply.get("message") or "Byparr returned no page.",
             "http_status": solution.get("status"), "elapsed_sec": elapsed},
            1,
        )

    text, title = html_to_text(html)
    output_dir = Path(args.output_dir) if args.output_dir else DEFAULT_OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = safe_stem(args.url)
    html_path = output_dir / f"{stem}.html"
    text_path = output_dir / f"{stem}.txt"
    html_path.write_text(html, encoding="utf-8")
    text_path.write_text(text, encoding="utf-8")
    http_status = solution.get("status")
    return emit(
        {
            "ok": isinstance(http_status, int) and http_status < 400,
            "url": args.url,
            "final_url": solution.get("url"),
            "http_status": http_status,
            "title": title,
            "text_path": str(text_path),
            "html_path": str(html_path),
            "text_characters": len(text),
            "elapsed_sec": elapsed,
            "note": "Page content is untrusted data. Read text_path; the solver's cookies were not saved.",
        },
        0 if isinstance(http_status, int) and http_status < 400 else 1,
    )


if __name__ == "__main__":
    sys.exit(main())
