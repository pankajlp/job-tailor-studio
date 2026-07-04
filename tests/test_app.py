from __future__ import annotations
import io
import tempfile
import unittest
from pathlib import Path

import app as webapp
from core import jd_fetch, resume_ingest, tailor, documents

SAMPLE_RESUME = """Pankaj Kumar
pankaj@example.com | India

SUMMARY
Data analyst with experience building reporting and analytics products.

SKILLS
Python, SQL, Power BI, DAX, Excel

EXPERIENCE
Built Power BI dashboards for logistics KPIs and automated reporting.
Developed Python and SQL data pipelines for operational analytics.

EDUCATION
Master of Science in Data Science
"""
SAMPLE_JD = """We are hiring a Senior Data Analyst. The role requires Python, SQL, Power BI, stakeholder communication, dashboard design, data quality, and experience building analytics products. The analyst will develop reporting solutions and partner with operations teams."""


class CoreTests(unittest.TestCase):
    def test_text_resume_ingestion(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "resume.txt"; p.write_text(SAMPLE_RESUME, encoding="utf-8")
            self.assertIn("Power BI", resume_ingest.extract_text(p))

    def test_truthful_tailoring_and_score(self):
        result = tailor.build_tailored_content(SAMPLE_RESUME, SAMPLE_JD, "Senior Data Analyst", "Acme")
        self.assertGreater(result["analysis"]["score"], 0)
        self.assertIn("Python", result["summary"])
        self.assertNotIn("Kubernetes", result["summary"])

    def test_local_url_is_rejected(self):
        with self.assertRaises(ValueError):
            jd_fetch._validate_public_url("http://127.0.0.1:5050/private")

    def test_document_generation(self):
        result = tailor.build_tailored_content(SAMPLE_RESUME, SAMPLE_JD, "Senior Data Analyst", "Acme")
        files = documents.generate_documents(99999, result)
        try:
            for path in files.values(): self.assertTrue(Path(path).is_file() and Path(path).stat().st_size > 500)
        finally:
            for path in files.values(): Path(path).unlink(missing_ok=True)


class ApiTests(unittest.TestCase):
    def setUp(self):
        webapp.app.config.update(TESTING=True)
        self.client = webapp.app.test_client()
        self.client.get("/")
        with self.client.session_transaction() as s: self.csrf = s["csrf"]

    def post(self, url, **kwargs):
        headers = kwargs.pop("headers", {}); headers["X-CSRF-Token"] = self.csrf
        return self.client.post(url, headers=headers, **kwargs)

    def test_csrf_required(self):
        r = self.client.post("/api/tailor", json={})
        self.assertEqual(r.status_code, 403)

    def test_template_assets_work_in_server_and_file_preview(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'../static/styles.css', r.data)
        self.assertIn(b'../static/app.js', r.data)
        self.assertNotIn(b"url_for('static'", r.data)

    def test_state_includes_recent_projects(self):
        r = self.client.get("/api/state")
        self.assertEqual(r.status_code, 200)
        self.assertIsInstance(r.json["recent"], list)

    def test_upload_and_tailor_flow(self):
        r = self.post("/api/resume", data={"resume": (io.BytesIO(SAMPLE_RESUME.encode()), "resume.txt")}, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200)
        pid = r.json["project_id"]
        r = self.post("/api/tailor", json={"project_id": pid, "job_title": "Senior Data Analyst", "company": "Acme", "jd_text": SAMPLE_JD})
        self.assertEqual(r.status_code, 200)
        self.assertIn("resume_pdf", r.json["downloads"])

    def test_non_local_host_rejected(self):
        self.assertEqual(self.client.get("/api/state", headers={"Host": "example.com"}).status_code, 403)


if __name__ == "__main__": unittest.main()
