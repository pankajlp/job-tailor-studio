from __future__ import annotations
import secrets
from pathlib import Path
from flask import Flask, jsonify, render_template, request, send_file, session, redirect, url_for

from core import store, resume_ingest, jd_fetch, tailor, documents, gmail_service
from core.config import ROOT, OUTPUT, SECRET_KEY, MAX_UPLOAD_BYTES

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config.update(MAX_CONTENT_LENGTH=MAX_UPLOAD_BYTES, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")


@app.before_request
def local_only_and_csrf():
    host = request.host.rsplit(":", 1)[0].strip("[]").lower()
    if host not in {"127.0.0.1", "localhost", "::1"}:
        return jsonify({"ok": False, "error": "Job Tailor Studio is local-only"}), 403
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        expected = session.get("csrf", "")
        supplied = request.headers.get("X-CSRF-Token", "")
        if not expected or not secrets.compare_digest(expected, supplied):
            return jsonify({"ok": False, "error": "Invalid session token; reload the page"}), 403


@app.errorhandler(413)
def too_large(_):
    return jsonify({"ok": False, "error": "Upload exceeds the 10 MB limit"}), 413


@app.errorhandler(Exception)
def handle_error(exc):
    if app.debug:
        raise exc
    code = getattr(exc, "code", 500)
    if code >= 500:
        app.logger.exception("Request failed")
    return jsonify({"ok": False, "error": str(exc) if code < 500 or isinstance(exc, ValueError) else "Unexpected server error"}), code


@app.get("/")
def home():
    session.setdefault("csrf", secrets.token_urlsafe(24))
    recent = [dict(x) for x in store.recent_projects()]
    return render_template("index.html", csrf=session["csrf"], recent=recent)


@app.get("/api/state")
def state():
    recent = [dict(x) for x in store.recent_projects()]
    return jsonify({"ok": True, "gmail_configured": gmail_service.available(),
                    "gmail_connected": gmail_service.connected(), "recent": recent})


@app.post("/api/resume")
def upload_resume():
    file = request.files.get("resume")
    if not file or not file.filename:
        return jsonify({"ok": False, "error": "Choose a PDF, DOCX, or TXT resume"}), 400
    path, text = resume_ingest.save_upload(file)
    project_id = store.create_project(Path(file.filename).name, str(path), text)
    sections = resume_ingest.parse_sections(text)
    return jsonify({"ok": True, "project_id": project_id, "filename": Path(file.filename).name,
                    "characters": len(text), "sections": {k: len(v) for k, v in sections.items()}})


@app.post("/api/jd/fetch")
def fetch_jd():
    data = request.get_json() or {}
    url = str(data.get("url", "")).strip()
    result = jd_fetch.fetch_job_description(url)
    return jsonify({"ok": True, **result})


@app.post("/api/tailor")
def tailor_project():
    data = request.get_json() or {}
    try: project_id = int(data.get("project_id"))
    except Exception: return jsonify({"ok": False, "error": "Upload a resume first"}), 400
    project = store.get_project(project_id)
    if not project:
        return jsonify({"ok": False, "error": "Project not found"}), 404
    job_title = str(data.get("job_title", "")).strip()[:200]
    company = str(data.get("company", "")).strip()[:200]
    jd_url = str(data.get("jd_url", "")).strip()[:2000]
    jd_text = str(data.get("jd_text", "")).strip()[:50000]
    if not job_title:
        return jsonify({"ok": False, "error": "Enter the target job title"}), 400
    content = tailor.build_tailored_content(project["resume_text"], jd_text, job_title, company)
    files = documents.generate_documents(project_id, content)
    store.update_project(project_id, job_title=job_title, company=company, jd_url=jd_url,
                         jd_text=jd_text, match_score=content["analysis"]["score"])
    for kind, path in files.items(): store.add_artifact(project_id, kind, str(path))
    return jsonify({
        "ok": True, "project_id": project_id, "analysis": content["analysis"],
        "summary": content["summary"], "cover_letter": content["cover_letter"],
        "downloads": {k: url_for("download", name=Path(v).name) for k, v in files.items()},
    })


@app.get("/download/<name>")
def download(name):
    safe = Path(name).name
    path = (OUTPUT / safe).resolve()
    if OUTPUT.resolve() not in path.parents or not path.is_file():
        return jsonify({"ok": False, "error": "File not found"}), 404
    return send_file(path, as_attachment=True, download_name=safe)


@app.get("/gmail/connect")
def gmail_connect():
    state = secrets.token_urlsafe(24)
    session["gmail_oauth_state"] = state
    callback = url_for("gmail_callback", _external=True)
    return redirect(gmail_service.authorization_url(callback, state))


@app.get("/gmail/callback")
def gmail_callback():
    state = session.pop("gmail_oauth_state", "")
    if not state or not secrets.compare_digest(state, request.args.get("state", "")):
        return "Invalid OAuth state", 400
    gmail_service.finish_authorization(url_for("gmail_callback", _external=True), state, request.url)
    return redirect(url_for("home", gmail="connected"))


@app.get("/api/gmail/invites")
def gmail_invites():
    if not gmail_service.connected():
        return jsonify({"ok": False, "error": "Connect Gmail first"}), 400
    days = max(1, min(int(request.args.get("days", 30)), 90))
    return jsonify({"ok": True, "items": gmail_service.scan_invites(days=days)})


if __name__ == "__main__":
    print("\n  Job Tailor Studio: http://127.0.0.1:5050\n")
    app.run(host="127.0.0.1", port=5050, debug=False)
