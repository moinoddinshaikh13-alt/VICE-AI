"""Bounded, read-only public web page extraction for Vice.

This module never submits forms, runs JavaScript, reads browser cookies, or clicks links.
It accepts only public HTTP(S) hosts and validates every redirect target.
"""
from html.parser import HTMLParser
from urllib.parse import urlparse, urlunparse
import socket
from .safe_http import validate_public_url as _validate_public_url, safe_http_get

MAX_RESPONSE_BYTES = 2_000_000
MAX_TEXT_CHARS = 30_000
TIMEOUT_SECONDS = 12
MAX_REDIRECTS = 5
USER_AGENT = "ViceReadOnly/0.5 (+local user-initiated page reader)"

class UnsafeURL(ValueError):
    pass

def validate_public_url(url):
    try:
        safe, _host, _port, _addresses = _validate_public_url(url)
        return safe
    except ValueError as exc:
        raise UnsafeURL(str(exc)) from exc

class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "canvas", "template"}
    BLOCK = {"p", "div", "br", "li", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "main", "header", "footer"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.parts = []
        self.title_parts = []
        self.in_title = False
    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip_depth += 1
        if tag == "title":
            self.in_title = True
        if not self.skip_depth and tag in self.BLOCK:
            self.parts.append("\n")
    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip_depth:
            self.skip_depth -= 1
        if tag == "title":
            self.in_title = False
        if not self.skip_depth and tag in self.BLOCK:
            self.parts.append("\n")
    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)
        if not self.skip_depth:
            cleaned = " ".join(data.split())
            if cleaned:
                self.parts.append(cleaned + " ")

def read_public_page(url):
    safe_url = validate_public_url(url)
    response = safe_http_get(
        safe_url,
        max_bytes=MAX_RESPONSE_BYTES,
        timeout=TIMEOUT_SECONDS,
        accepted_types={"text/html", "application/xhtml+xml", "text/plain"},
    )
    final_url = response["url"]
    content_type = response["content_type"]
    decoded = response["body"].decode(response["charset"], errors="replace")
    if content_type == "text/plain":
        title, text = final_url, decoded
    else:
        parser = _TextExtractor()
        parser.feed(decoded)
        title = " ".join(" ".join(parser.title_parts).split()) or final_url
        text = "".join(parser.parts)
    text = "\\n".join(line.strip() for line in text.splitlines() if line.strip())
    if not text.strip():
        raise ValueError("No readable page text was found.")
    truncated = len(text) > MAX_TEXT_CHARS
    text = text[:MAX_TEXT_CHARS]
    return {"url": final_url, "title": title[:300], "text": text, "truncated": truncated}
