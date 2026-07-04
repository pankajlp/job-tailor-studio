# Job Tailor Studio

A local-first web application that turns a master résumé and a job description
into a focused résumé and cover letter. A JD can be pasted, imported from a public
job URL, or selected from recent recruiter/job messages in Gmail.

## Features

- Upload PDF, DOCX, or TXT résumés (10 MB maximum).
- Paste a JD or import one from a public URL.
- Optional Gmail read-only OAuth scan for recent job invitations.
- Evidence-based tailoring: reorders and emphasizes existing experience without
  claiming missing skills.
- ATS-style matched/missing keyword analysis.
- Download résumé and cover letter in DOCX and PDF.
- Local SQLite project history.
- Localhost-only server, CSRF protection, SSRF-safe URL importer, safe file paths,
  and no Gmail write permissions.

## Quick start

```powershell
cd C:\Users\panka\Downloads\job-tailor-studio
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Then open <http://127.0.0.1:5050>, or double-click `Start Job Tailor Studio.bat`.

## Gmail setup (optional)

1. Open Google Cloud Console and create or select a project.
2. Enable the **Gmail API**.
3. Configure the OAuth consent screen. For a personal app in testing mode, add
   your Gmail address as a test user.
4. Create an OAuth client of type **Web application**.
5. Add this authorized redirect URI exactly:
   `http://127.0.0.1:5050/gmail/callback`
6. Download its JSON file and save it as:
   `config/google_client_secret.json`
7. Restart the app and click **Connect Gmail**.

Only `gmail.readonly` is requested. The OAuth token remains in
`data/gmail_token.json`, which is ignored by Git. Revoke access at any time from
your Google Account security settings or delete that local token.

## Tests

```powershell
python -m unittest discover -s tests -v
node --check static/app.js
```

## Important limitations

- Review every generated statement and document before applying.
- A scanned/image-only PDF needs OCR before upload.
- Some JavaScript-rendered or protected job pages cannot be imported; paste the
  visible JD instead.
- The app does not bypass Cloudflare, CAPTCHAs, authentication, or bot controls.
- Gmail scanning never sends, deletes, labels, or modifies messages.

## Project layout

```text
app.py                 Flask routes and security boundary
core/resume_ingest.py  PDF/DOCX/TXT extraction
core/jd_fetch.py       Public job-page importer
core/tailor.py         Evidence-based tailoring and match scoring
core/documents.py      DOCX/PDF generation
core/gmail_service.py  Read-only Gmail OAuth and invite discovery
core/store.py          SQLite persistence
templates/             Frontend HTML
static/                Frontend CSS and JavaScript
tests/                 Unit and API tests
```
