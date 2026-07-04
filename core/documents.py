from __future__ import annotations
import html
import re
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from .config import OUTPUT


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")[:60] or "application"


def _identity(sections: dict) -> tuple[str, str]:
    header = sections.get("header", [])
    name = header[0] if header else "Candidate"
    contact = " | ".join(header[1:4])
    return name[:100], contact[:300]


def _setup_doc() -> Document:
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = sec.bottom_margin = Inches(.55)
    sec.left_margin = sec.right_margin = Inches(.7)
    normal = doc.styles["Normal"]
    normal.font.name = "Aptos"
    normal.font.size = Pt(9.5)
    normal.font.color.rgb = RGBColor(35, 45, 57)
    normal.paragraph_format.space_after = Pt(3)
    return doc


def _heading(doc: Document, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(3)
    run = p.add_run(text.upper())
    run.bold = True; run.font.size = Pt(10); run.font.color.rgb = RGBColor(32, 91, 133)


def generate_documents(project_id: int, content: dict) -> dict:
    sections = content["sections"]
    name, contact = _identity(sections)
    base = f"{project_id}_{slug(content['company'])}_{slug(content['job_title'])}"
    resume_docx = OUTPUT / f"resume_{base}.docx"
    cover_docx = OUTPUT / f"cover_letter_{base}.docx"
    resume_pdf = OUTPUT / f"resume_{base}.pdf"
    cover_pdf = OUTPUT / f"cover_letter_{base}.pdf"

    doc = _setup_doc()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(name); r.bold = True; r.font.size = Pt(18); r.font.color.rgb = RGBColor(20, 52, 76)
    if contact:
        p = doc.add_paragraph(contact); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _heading(doc, "Professional summary"); doc.add_paragraph(content["summary"])
    if content["skills"]:
        _heading(doc, "Relevant skills"); doc.add_paragraph(" • ".join(content["skills"]))
    if content["highlights"]:
        _heading(doc, "Selected highlights")
        for line in content["highlights"]:
            doc.add_paragraph(line, style="List Bullet")
    for key, label in (("experience", "Experience"), ("projects", "Projects"), ("education", "Education"), ("certifications", "Certifications")):
        lines = sections.get(key, [])
        if lines:
            _heading(doc, label)
            for line in lines:
                doc.add_paragraph(line)
    doc.save(resume_docx)

    cover = _setup_doc()
    p = cover.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(name); r.bold = True; r.font.size = Pt(16)
    for block in content["cover_letter"].split("\n\n"):
        cover.add_paragraph(block)
    cover.save(cover_docx)

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ResumeName", parent=styles["Title"], alignment=TA_CENTER, textColor=HexColor("#14344c"), fontSize=17, leading=20, spaceAfter=4))
    styles.add(ParagraphStyle(name="ResumeContact", parent=styles["BodyText"], alignment=TA_CENTER, fontSize=8, textColor=HexColor("#5d6b78"), spaceAfter=8))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], textColor=HexColor("#205b85"), fontSize=10, leading=12, spaceBefore=7, spaceAfter=3))
    styles.add(ParagraphStyle(name="SmallBody", parent=styles["BodyText"], fontSize=8.5, leading=11, spaceAfter=3))

    story = [Paragraph(html.escape(name), styles["ResumeName"])]
    if contact: story.append(Paragraph(html.escape(contact), styles["ResumeContact"]))
    story += [Paragraph("PROFESSIONAL SUMMARY", styles["Section"]), Paragraph(html.escape(content["summary"]), styles["SmallBody"])]
    if content["skills"]:
        story += [Paragraph("RELEVANT SKILLS", styles["Section"]), Paragraph(html.escape(" • ".join(content["skills"])), styles["SmallBody"])]
    if content["highlights"]:
        story.append(Paragraph("SELECTED HIGHLIGHTS", styles["Section"]))
        for line in content["highlights"]: story.append(Paragraph("• " + html.escape(line), styles["SmallBody"]))
    for key, label in (("experience", "EXPERIENCE"), ("projects", "PROJECTS"), ("education", "EDUCATION"), ("certifications", "CERTIFICATIONS")):
        if sections.get(key):
            story.append(Paragraph(label, styles["Section"]))
            for line in sections[key]: story.append(Paragraph(html.escape(line), styles["SmallBody"]))
    SimpleDocTemplate(str(resume_pdf), pagesize=A4, rightMargin=16*mm, leftMargin=16*mm, topMargin=13*mm, bottomMargin=13*mm).build(story)

    cstory = [Paragraph(html.escape(name), styles["ResumeName"]), Spacer(1, 8)]
    for block in content["cover_letter"].split("\n\n"):
        cstory += [Paragraph(html.escape(block).replace("\n", "<br/>"), styles["BodyText"]), Spacer(1, 8)]
    SimpleDocTemplate(str(cover_pdf), pagesize=A4, rightMargin=22*mm, leftMargin=22*mm, topMargin=20*mm, bottomMargin=20*mm).build(cstory)
    return {"resume_docx": resume_docx, "resume_pdf": resume_pdf, "cover_docx": cover_docx, "cover_pdf": cover_pdf}
