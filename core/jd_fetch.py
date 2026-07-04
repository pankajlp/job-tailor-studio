from __future__ import annotations
import ipaddress
import re
import socket
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup

MAX_BYTES = 2_000_000


def _validate_public_url(url: str):
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Enter a valid public HTTP(S) job URL")
    if parsed.username or parsed.password:
        raise ValueError("URLs containing credentials are not allowed")
    for info in socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80)):
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise ValueError("Private, local, and reserved addresses are not allowed")


def fetch_job_description(url: str, _redirects: int = 0) -> dict:
    if _redirects > 5:
        raise ValueError("Too many redirects while importing the job page")
    _validate_public_url(url)
    response = requests.get(url, timeout=(8, 20), allow_redirects=False,
                            headers={"User-Agent": "JobTailorStudio/1.0 (+local personal tool)"}, stream=True)
    if response.is_redirect:
        target = response.headers.get("Location", "")
        from urllib.parse import urljoin
        return fetch_job_description(urljoin(url, target), _redirects + 1)
    response.raise_for_status()
    if "text/html" not in response.headers.get("Content-Type", ""):
        raise ValueError("The URL did not return an HTML job page")
    raw = b""
    for chunk in response.iter_content(65536):
        raw += chunk
        if len(raw) > MAX_BYTES:
            raise ValueError("Job page is too large")
    soup = BeautifulSoup(raw, "html.parser")
    for bad in soup(["script", "style", "nav", "footer", "header", "noscript", "svg"]):
        bad.decompose()
    title = (soup.title.string or "").strip() if soup.title else ""
    candidates = soup.select("[class*='description' i], [id*='description' i], article, main")
    node = max(candidates, key=lambda n: len(n.get_text(" ", strip=True)), default=soup.body or soup)
    text = re.sub(r"\n{3,}", "\n\n", node.get_text("\n", strip=True))
    if len(text) < 120:
        raise ValueError("Could not extract a useful job description; paste the JD instead")
    return {"title": title[:300], "text": text[:50000], "url": url}
