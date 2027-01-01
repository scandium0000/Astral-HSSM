"""Bounded HTTP fetcher with host allowlisting, robots rules and sitemap support."""
from __future__ import annotations

import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

from .web_common import SafeRedirectHandler, safe_url


class WebFetcher:
    def __init__(self, global_cfg: dict[str, Any]):
        self.user_agent = global_cfg.get("user_agent", "AstralCorpusBot/0.1")
        self.user_agent_token = global_cfg.get("robots_token", "AstralCorpusBot")
        self.timeout = int(global_cfg.get("timeout_seconds", 20))
        self.max_bytes = int(global_cfg.get("max_response_bytes", 2_000_000))
        self.delay = float(global_cfg.get("min_delay_seconds", 5))
        self.last_request: dict[str, float] = {}
        self.robots_cache: dict[str, Any] = {}
        self.openers: dict[tuple[str, ...], Any] = {}

    def _opener(self, hosts: set[str]):
        key = tuple(sorted(hosts))
        if key not in self.openers:
            self.openers[key] = urllib.request.build_opener(SafeRedirectHandler(hosts))
        return self.openers[key]

    def get_bytes(self, url: str, hosts: set[str], max_bytes: int | None = None):
        normalized = safe_url(url, hosts)
        if not normalized:
            raise ValueError(f"URL rejected by host/scheme policy: {url}")
        host = urllib.parse.urlsplit(normalized).hostname or ""
        elapsed = time.monotonic() - self.last_request.get(host, 0.0)
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        request = urllib.request.Request(normalized, headers={
            "User-Agent": self.user_agent,
            "Accept": "text/html, text/plain, application/xml;q=0.9, */*;q=0.1",
        })
        try:
            with self._opener(hosts).open(request, timeout=self.timeout) as response:
                final_url = safe_url(response.geturl(), hosts)
                if not final_url:
                    raise ValueError("Final URL rejected by host policy")
                content_type = response.headers.get_content_type().lower()
                cap = max_bytes or self.max_bytes
                length = response.headers.get("Content-Length")
                if length and int(length) > cap:
                    raise ValueError(f"Response exceeds configured size cap ({length} bytes)")
                data = response.read(cap + 1)
                if len(data) > cap:
                    raise ValueError("Response exceeded configured size cap")
                return data, content_type, response.headers, final_url
        finally:
            # Count failed HTTP attempts too, so 404/429/5xx responses cannot cause rapid retries.
            self.last_request[host] = time.monotonic()

    def robots_allowed(self, url: str, hosts: set[str]) -> bool:
        p = urllib.parse.urlsplit(url)
        origin = f"{p.scheme}://{p.netloc}"
        if origin not in self.robots_cache:
            robots_url = origin + "/robots.txt"
            from urllib.robotparser import RobotFileParser
            parser = RobotFileParser()
            parser.set_url(robots_url)
            try:
                data, _, _, _ = self.get_bytes(robots_url, hosts, max_bytes=256_000)
                parser.parse(data.decode("utf-8", "replace").splitlines())
                self.robots_cache[origin] = parser
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    parser.parse([])
                    self.robots_cache[origin] = parser
                else:
                    self.robots_cache[origin] = None
            except Exception:
                self.robots_cache[origin] = None
        parser = self.robots_cache[origin]
        if parser is None or not parser.can_fetch(self.user_agent_token, url):
            return False
        crawl_delay = parser.crawl_delay(self.user_agent_token) or parser.crawl_delay("*")
        request_rate = parser.request_rate(self.user_agent_token) or parser.request_rate("*")
        if crawl_delay:
            self.delay = max(self.delay, float(crawl_delay))
        if request_rate and request_rate.requests > 0:
            self.delay = max(self.delay, float(request_rate.seconds) / request_rate.requests)
        return True

    def sitemap_urls(self, sitemap_url: str, hosts: set[str], limit: int) -> list[str]:
        if not self.robots_allowed(sitemap_url, hosts):
            return []
        data, content_type, _, _ = self.get_bytes(sitemap_url, hosts, max_bytes=5_000_000)
        if "xml" not in content_type and not data.lstrip().startswith(b"<?xml"):
            return []
        try:
            root = ET.fromstring(data)
        except ET.ParseError:
            return []
        urls: list[str] = []
        for elem in root.iter():
            if elem.tag.rsplit("}", 1)[-1] == "loc" and elem.text:
                normalized = safe_url(elem.text.strip(), hosts)
                if normalized:
                    urls.append(normalized)
                    if len(urls) >= limit:
                        break
        return urls
