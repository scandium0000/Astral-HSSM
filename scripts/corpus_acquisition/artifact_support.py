"""Safety, robots and hashing helpers for fixed artifact downloads."""
from __future__ import annotations

import hashlib
import ipaddress
import socket
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def resolve_public(host: str) -> bool:
    try:
        addresses = {ipaddress.ip_address(host)}
    except ValueError:
        try:
            addresses = {ipaddress.ip_address(x[4][0]) for x in socket.getaddrinfo(host, None)}
        except OSError:
            return False
    return bool(addresses) and all(ip.is_global for ip in addresses)


def validate_url(url: str, hosts: set[str]) -> str:
    p = urllib.parse.urlsplit(url)
    host = (p.hostname or "").lower().rstrip(".")
    if p.scheme.lower() != "https" or not host or p.username or p.password:
        raise ValueError("Only credential-free HTTPS URLs are accepted")
    if (p.port or 443) != 443:
        raise ValueError("Only the default HTTPS port 443 is accepted")
    if not any(host == h or host.endswith("." + h) for h in hosts):
        raise ValueError(f"Host is not allowlisted: {host}")
    if not resolve_public(host):
        raise ValueError(f"Host does not resolve exclusively to public IP addresses: {host}")
    return urllib.parse.urlunsplit(("https", p.netloc, p.path or "/", p.query, ""))


class RedirectGuard(urllib.request.HTTPRedirectHandler):
    def __init__(self, hosts: set[str]):
        super().__init__()
        self.hosts = hosts
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_url(urllib.parse.urljoin(req.full_url, newurl), self.hosts)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def robots_permit(url: str, hosts: set[str], user_agent: str, robot_token: str, opener: Any) -> bool:
    parsed = urllib.parse.urlsplit(url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    robots_url = origin + "/robots.txt"
    parser = urllib.robotparser.RobotFileParser()
    parser.set_url(robots_url)
    request = urllib.request.Request(robots_url, headers={"User-Agent": user_agent})
    try:
        with opener.open(request, timeout=20) as response:
            if response.headers.get("Content-Length") and int(response.headers["Content-Length"]) > 256_000:
                return False
            data = response.read(256_001)
            if len(data) > 256_000:
                return False
            parser.parse(data.decode("utf-8", "replace").splitlines())
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            return False
        parser.parse([])
    except Exception:
        return False
    return parser.can_fetch(robot_token, url)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


