from __future__ import annotations
from collections import Counter
import re
from .resume_ingest import parse_sections

STOP = set("a an and are as at be by for from has have if in into is it its of on or our that the their this to was we will with you your role job work working experience required preferred looking about who what where when using use".split())
TECH = re.compile(r"\b(?:python|sql|power bi|tableau|excel|dax|etl|aws|azure|gcp|docker|kubernetes|spark|databricks|machine learning|deep learning|llm|rag|generative ai|nlp|pandas|scikit-learn|tensorflow|pytorch|snowflake|dbt|airflow|javascript|typescript|react|java|c\+\+|power automate|power apps)\b", re.I)


def keywords(text: str, limit: int = 35) -> list[str]:
    phrases = [m.group(0).lower() for m in TECH.finditer(text)]
    words = re.findall(r"[a-z][a-z0-9+#.-]{2,}", text.lower())
    counts = Counter(phrases + [w for w in words if w not in STOP and not w.isdigit()])
    return [w for w, _ in counts.most_common(limit)]


def ats_score(resume_text: str, jd_text: str) -> dict:
    wanted = keywords(jd_text)
    resume = resume_text.lower()
    matched = [k for k in wanted if k in resume]
    missing = [k for k in wanted if k not in resume]
    score = round(100 * len(matched) / len(wanted)) if wanted else 0
    return {"score": score, "matched": matched, "missing": missing[:18], "keywords": wanted}


def _sentences(text: str) -> list[str]:
    lines = [re.sub(r"^[•\-*–—]+\s*", "", x.strip()) for x in text.splitlines()]
    return [x for x in lines if len(x) >= 25]


def _relevance(line: str, wanted: list[str]) -> int:
    low = line.lower()
    return sum(3 if " " in key else 1 for key in wanted if key in low)


def build_tailored_content(resume_text: str, jd_text: str, job_title: str, company: str) -> dict:
    if len(jd_text.strip()) < 80:
        raise ValueError("Paste or import a fuller job description before tailoring")
    sections = parse_sections(resume_text)
    analysis = ats_score(resume_text, jd_text)
    wanted = analysis["keywords"]
    evidence = sorted(_sentences(resume_text), key=lambda x: (_relevance(x, wanted), len(x)), reverse=True)
    best = [x for x in evidence if _relevance(x, wanted) > 0][:5] or evidence[:4]
    skills_source = " ".join(sections.get("skills", [])) + " " + resume_text
    tech_wanted = list(dict.fromkeys(m.group(0).lower() for m in TECH.finditer(jd_text)))
    owned_skills = [k for k in tech_wanted if k in skills_source.lower()]
    pretty = {"sql": "SQL", "python": "Python", "power bi": "Power BI", "dax": "DAX",
              "etl": "ETL", "llm": "LLM", "rag": "RAG", "aws": "AWS", "gcp": "GCP"}
    display_skills = [pretty.get(k, k.title()) for k in owned_skills]
    existing_summary = sections.get("summary", [])
    summary_seed = existing_summary[0] if existing_summary else (best[0] if best else "Experienced professional")
    summary = summary_seed.rstrip(".") + "."
    if display_skills:
        summary += f" Relevant strengths for this {job_title or 'role'} include " + ", ".join(display_skills[:8]) + "."
    company_name = company or "your organization"
    proof = " ".join(best[:3])
    cover = (
        f"Dear Hiring Team,\n\n"
        f"I am applying for the {job_title or 'advertised position'} at {company_name}. "
        f"My background aligns with the role through {', '.join(display_skills[:6]) if display_skills else 'the experience outlined in my resume'}.\n\n"
        f"In particular, {proof}\n\n"
        f"I would welcome the opportunity to discuss how this experience could support {company_name}'s priorities. "
        f"Thank you for your consideration.\n\nSincerely"
    )
    # Preserve source sections; only ordering and the new evidence-based summary change.
    return {
        "summary": summary,
        "skills": display_skills,
        "highlights": best,
        "sections": sections,
        "cover_letter": cover,
        "analysis": analysis,
        "job_title": job_title,
        "company": company,
    }
