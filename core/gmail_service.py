from __future__ import annotations
import base64
import json
import re
from email.utils import parseaddr
from pathlib import Path
from .config import CONFIG, DATA

CLIENT_SECRET = CONFIG / "google_client_secret.json"
TOKEN = DATA / "gmail_token.json"
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def available() -> bool:
    return CLIENT_SECRET.exists()


def connected() -> bool:
    return TOKEN.exists()


def authorization_url(redirect_uri: str, state: str) -> str:
    if not available():
        raise ValueError("Add config/google_client_secret.json from Google Cloud first")
    from google_auth_oauthlib.flow import Flow
    flow = Flow.from_client_secrets_file(str(CLIENT_SECRET), scopes=SCOPES, state=state)
    flow.redirect_uri = redirect_uri
    url, _ = flow.authorization_url(access_type="offline", include_granted_scopes="true", prompt="consent")
    return url


def finish_authorization(redirect_uri: str, state: str, authorization_response: str):
    from google_auth_oauthlib.flow import Flow
    flow = Flow.from_client_secrets_file(str(CLIENT_SECRET), scopes=SCOPES, state=state)
    flow.redirect_uri = redirect_uri
    flow.fetch_token(authorization_response=authorization_response)
    TOKEN.write_text(flow.credentials.to_json(), encoding="utf-8")


def _service():
    if not connected():
        raise ValueError("Gmail is not connected")
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def _headers(payload: dict) -> dict:
    return {h["name"].lower(): h["value"] for h in payload.get("headers", [])}


def _body(payload: dict) -> str:
    chunks = []
    def walk(part):
        mime = part.get("mimeType", "")
        data = part.get("body", {}).get("data")
        if data and mime in {"text/plain", "text/html"}:
            try: chunks.append((mime, base64.urlsafe_b64decode(data + "===").decode("utf-8", "replace")))
            except Exception: pass
        for child in part.get("parts", []): walk(child)
    walk(payload)
    plain = [v for m, v in chunks if m == "text/plain"]
    text = "\n".join(plain or [v for _, v in chunks])
    if "<" in text:
        from bs4 import BeautifulSoup
        text = BeautifulSoup(text, "html.parser").get_text("\n", strip=True)
    return re.sub(r"\n{3,}", "\n\n", text)[:40000]


def _company(sender: str, subject: str) -> str:
    display, email = parseaddr(sender)
    if display and not re.search(r"no.?reply|recruit|talent|jobs?", display, re.I):
        return display[:120]
    domain = email.split("@")[-1].split(".")[0] if "@" in email else ""
    patterns = [r"(?:at|from|with)\s+([A-Z][A-Za-z0-9 &.-]{2,50})", r"([A-Z][A-Za-z0-9 &.-]{2,50})\s+(?:is hiring|invites)"]
    for pattern in patterns:
        m = re.search(pattern, subject)
        if m: return m.group(1).strip(" -|")
    return domain.title()


def scan_invites(days: int = 30, limit: int = 30) -> list[dict]:
    service = _service()
    query = f"newer_than:{max(1,min(days,90))}d (interview OR opportunity OR recruiter OR application OR hiring OR vacancy OR position)"
    ids = service.users().messages().list(userId="me", q=query, maxResults=min(limit, 50)).execute().get("messages", [])
    out = []
    for item in ids:
        msg = service.users().messages().get(userId="me", id=item["id"], format="full").execute()
        payload = msg.get("payload", {}); headers = _headers(payload); body = _body(payload)
        subject = headers.get("subject", "(no subject)")
        links = re.findall(r"https?://[^\s<>\]\)\"']+", body)
        job_links = [u.rstrip(".,") for u in links if re.search(r"job|career|apply|greenhouse|lever|workday|ashby|smartrecruit", u, re.I)]
        out.append({
            "id": item["id"], "subject": subject[:300], "from": headers.get("from", "")[:300],
            "date": headers.get("date", "")[:100], "company": _company(headers.get("from", ""), subject),
            "snippet": msg.get("snippet", "")[:500], "body": body, "job_url": job_links[0] if job_links else "",
        })
    return out
