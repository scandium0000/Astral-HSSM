"""Shared URL, hashing, date and HTML extraction helpers for the web collector."""
from __future__ import annotations

import hashlib
import html
import ipaddress
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html.parser import HTMLParser

TRACKING_KEYS = {"fbclid", "gclid", "mc_cid", "mc_eid"}
SKIP_EXTENSIONS = {
    ".7z", ".avi", ".bmp", ".css", ".csv", ".doc", ".docx", ".epub",
    ".gif", ".gz", ".ico", ".jpeg", ".jpg", ".js", ".mp3", ".mp4",
    ".odt", ".png", ".ppt", ".pptx", ".rar", ".rss", ".svg", ".tar",
    ".tgz", ".webm", ".woff", ".woff2", ".xls", ".xlsx", ".xml", ".zip", ".pdf",
}
BLOCKED_IP_NETWORKS = tuple(map(ipaddress.ip_network, [
    "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8",
    "169.254.0.0/16", "172.16.0.0/12", "192.0.0.0/24", "192.0.2.0/24",
    "192.168.0.0/16", "198.18.0.0/15", "198.51.100.0/24",
    "203.0.113.0/24", "224.0.0.0/4", "240.0.0.0/4", "::/128", "::1/128",
    "fc00::/7", "fe80::/10", "2001:db8::/32", "ff00::/8",
]))


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def safe_url(url: str, allowed_hosts: set[str], allowed_ports: set[int] | None = None) -> str | None:
    """Normalize URL and reject off-list, local, reserved, credentialed or insecure targets.

    HTTPS-only: http:// seeds, redirects and final URLs are always rejected.
    Ports: only the default HTTPS port (443) and explicitly allowed ports pass.
    """
    try:
        p = urllib.parse.urlsplit(url.strip())
        if p.scheme.lower() != "https" or not p.hostname or p.username or p.password:
            return None
        port = p.port
        if port is None:
            port = 443
        if port not in (allowed_ports or {443}):
            return None
        host = p.hostname.lower().rstrip(".")
        if not any(host == h or host.endswith("." + h) for h in allowed_hosts):
            return None
        try:
            addresses = {ipaddress.ip_address(host)}
        except ValueError:
            try:
                addresses = {ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(host, None)}
            except OSError:
                return None
        if not addresses or any((not ip.is_global) or any(ip in net for net in BLOCKED_IP_NETWORKS) for ip in addresses):
            return None
        path = urllib.parse.quote(urllib.parse.unquote(p.path or "/"), safe="/%:@!$&'()*+,;=-._~")
        query = urllib.parse.urlencode([
            (k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True)
            if k.lower() not in TRACKING_KEYS and not k.lower().startswith("utm_")
        ], doseq=True)
        return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), path, query, ""))
    except (ValueError, UnicodeError):
        return None


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed_hosts: set[str]):
        super().__init__()
        self.allowed_hosts = allowed_hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urllib.parse.urljoin(req.full_url, newurl)
        if safe_url(target, self.allowed_hosts) is None:
            raise urllib.error.HTTPError(target, code, "Redirect target rejected by host policy", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, target)


class Extractor(HTMLParser):
    BLOCK_TAGS = {"address", "article", "blockquote", "br", "dd", "div", "dl", "dt", "figcaption", "h1", "h2", "h3", "h4", "h5", "h6", "li", "main", "p", "pre", "section", "table", "td", "th", "tr"}
    DROP_TAGS = {"script", "style", "noscript", "svg", "canvas", "iframe", "form", "nav", "footer", "aside", "template"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title_parts: list[str] = []
        self.lang = "und"
        self.robots: list[str] = []
        self._drop = 0
        self._in_title = False
        self.canonical: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "html" and a.get("lang"):
            self.lang = a["lang"].split("-", 1)[0].lower()
        if tag == "meta" and a.get("name", "").lower() in {"robots", "googlebot", "ai-policy", "training"}:
            self.robots.extend(a.get("content", "").lower().split(","))
        if tag == "link" and "canonical" in a.get("rel", "").lower().split() and a.get("href"):
            self.canonical = a["href"]
        if tag == "title":
            self._in_title = True
        if tag in self.DROP_TAGS:
            self._drop += 1
        if tag in self.BLOCK_TAGS and self._drop == 0:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        if tag in self.DROP_TAGS and self._drop:
            self._drop -= 1
        if tag in self.BLOCK_TAGS and self._drop == 0:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        if self._drop == 0:
            self.parts.append(data)

    def result(self) -> tuple[str, str, str, list[str], str | None]:
        raw = html.unescape("".join(self.parts)).replace("\xa0", " ")
        lines = [re.sub(r"[ \t\r\f\v]+", " ", x).strip() for x in raw.splitlines()]
        kept: list[str] = []
        for line in lines:
            if line and (not kept or kept[-1] != line):
                kept.append(line)
            elif not line and kept and kept[-1] != "":
                kept.append("")
        title = re.sub(r"\s+", " ", " ".join(self.title_parts)).strip()
        return title, "\n".join(kept).strip(), self.lang, self.robots, self.canonical


def extract_links(body: bytes, charset: str, base_url: str, allowed_hosts: set[str], limit: int = 200) -> list[str]:
    class LinkParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.links: list[str] = []
        def handle_starttag(self, tag, attrs):
            if tag.lower() == "a" and len(self.links) < limit:
                href = dict(attrs).get("href")
                if href:
                    self.links.append(href)
    parser = LinkParser()
    try:
        parser.feed(body.decode(charset, "replace"))
    except Exception:
        return []
    result: list[str] = []
    for link in parser.links:
        normalized = safe_url(urllib.parse.urljoin(base_url, link), allowed_hosts)
        if normalized and normalized not in result:
            result.append(normalized)
    return result
