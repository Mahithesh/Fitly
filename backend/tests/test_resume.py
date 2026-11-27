"""Resume upload tests. Files are built in memory; Gemini is replaced by a fake client."""

import io
from types import SimpleNamespace

import pytest

from app.resume.extract import ResumeError, extract_text
from app.resume.parse import job_titles, parse_resume, parse_with_rules, split_phrases
from app.services.search import provider_query

RESUME_LINES = [
    "PRIYA SHARMA",
    "Aspiring Data Analyst | priya.sharma@example.com | +91 98765 43210 | Hyderabad",
    "Career Objective",
    "Seeking an internship as a Data Analyst where I can use SQL and dashboards.",
    "Technical Skills",
    "Languages: Python, SQL",
    "Tools: Power BI, Advanced Excel, Tableau",
    "Education",
    "B.Tech in Computer Science, JNTU Hyderabad, 2025",
    "Projects",
    "Sales Dashboard",
    "- Built a Power BI report on 50,000 retail orders",
    "Churn Prediction",
    "- Trained a logistic regression model with Pandas and scikit-learn",
    "Experience",
    "Data Analyst Intern, Example Analytics, Jan 2025 - Jun 2025",
    "- Cleaned survey data and wrote weekly SQL reports",
    "Certifications",
    "Google Data Analytics Certificate",
]
RESUME_TEXT = "\n".join(RESUME_LINES)


def make_pdf(lines: list[str]) -> bytes:
    """A minimal one-page PDF with real text, built by hand."""

    def escape(line: str) -> str:
        return line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    body = "BT /F1 10 Tf 50 760 Td 14 TL " + " ".join(f"({escape(line)}) Tj T*" for line in lines) + " ET"
    stream = body.encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = io.BytesIO()
    output.write(b"%PDF-1.4\n")
    offsets = []
    for number, content in enumerate(objects, start=1):
        offsets.append(output.tell())
        output.write(f"{number} 0 obj\n".encode() + content + b"\nendobj\n")
    xref = output.tell()
    output.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        output.write(f"{offset:010d} 00000 n \n".encode())
    output.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return output.getvalue()


def make_docx(lines: list[str]) -> bytes:
    from docx import Document

    document = Document()
    for line in lines:
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_rules_parser_reads_the_sections():
    fields = parse_with_rules(RESUME_TEXT)
    assert fields.name == "Priya Sharma"
    assert fields.preferred_roles == ["Data Analyst"]
    assert fields.preferred_location == "Hyderabad"
    assert fields.job_type_preference == "internship"
    for skill in ("Python", "SQL", "Power BI", "Advanced Excel", "Tableau", "Pandas", "scikit-learn"):
        assert skill in fields.skills
    assert "JNTU Hyderabad" in fields.education
    assert "Data Analyst Intern, Example Analytics" in fields.experience
    assert fields.projects == ["Sales Dashboard", "Churn Prediction"]
    assert "Google Data Analytics Certificate" not in fields.experience


@pytest.mark.parametrize(
    ("filename", "builder"),
    [
        ("resume.pdf", make_pdf),
        ("resume.docx", make_docx),
        ("resume.txt", lambda lines: "\n".join(lines).encode("utf-8")),
    ],
)
def test_every_supported_format_yields_text(filename, builder):
    text = extract_text(filename, builder(RESUME_LINES))
    assert "PRIYA SHARMA" in text
    assert "Churn Prediction" in text


def test_unreadable_files_are_rejected():
    with pytest.raises(ResumeError, match="PDF, DOCX, or TXT"):
        extract_text("resume.doc", b"old word file")
    with pytest.raises(ResumeError, match="empty"):
        extract_text("resume.txt", b"")
    with pytest.raises(ResumeError, match="OCR"):
        extract_text("scan.pdf", make_pdf([]))


def test_upload_returns_a_draft_and_saves_nothing(client):
    response = client.post(
        "/profile/resume",
        files={"file": ("resume.pdf", make_pdf(RESUME_LINES), "application/pdf")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["method"] == "rules"
    assert any("GEMINI_API_KEY" in warning for warning in body["warnings"])
    assert body["profile"]["name"] == "Priya Sharma"
    assert "Power BI" in body["profile"]["skills"]
    assert client.get("/profile").status_code == 404

    saved = client.post("/profile", json=body["profile"])
    assert saved.status_code == 200
    assert saved.json()["preferred_roles"] == ["Data Analyst"]


def test_upload_rejects_bad_files(client):
    response = client.post("/profile/resume", files={"file": ("photo.png", b"\x89PNG", "image/png")})
    assert response.status_code == 400


def test_gemini_skills_must_appear_in_the_resume():
    returned = {
        "name": "Priya Sharma",
        "skills": ["Python", "SQL", "Power BI", "Kubernetes"],
        "education": "B.Tech in Computer Science, JNTU Hyderabad, 2025",
        "experience": "Data Analyst Intern, Example Analytics",
        "projects": ["Sales Dashboard", " "],
        "preferred_roles": ["Data Analyst"],
        "preferred_location": "Hyderabad",
        "job_type_preference": "internship",
    }
    calls = []

    def generate_content(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(parsed=returned, text="")

    fake = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    result = parse_resume(RESUME_TEXT, client=fake)
    assert result.method == "gemini"
    assert result.profile.skills == ["Python", "SQL", "Power BI"]
    assert result.profile.projects == ["Sales Dashboard"]
    assert any("Kubernetes" in warning for warning in result.warnings)
    assert "Resume text:" in calls[0]["contents"]


def test_descriptive_phrases_are_not_kept_as_skills():
    named, phrases = split_phrases(
        ["Python", "Model Training", "React.js", "machine learning", "structured thinking",
         "clean system design", "real-time facial recognition system"]
    )
    assert named == ["Python", "Model Training", "React.js", "machine learning"]
    assert phrases == ["structured thinking", "clean system design", "real-time facial recognition system"]


def test_fields_of_study_are_dropped_from_target_roles():
    assert job_titles(["AI Intern", "Artificial Intelligence", "Machine Learning"]) == ["AI Intern"]
    assert job_titles(["Machine Learning"]) == ["Machine Learning"]


def test_provider_query_prefers_a_job_title():
    profile = SimpleNamespace(preferred_roles=["Machine Learning", "ML Engineer"], skills=["Python"])
    assert provider_query(profile) == "ML Engineer"


def test_rules_method_never_calls_gemini():
    def generate_content(**kwargs):
        raise AssertionError("Gemini was called")

    fake = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    result = parse_resume(RESUME_TEXT, method="rules", client=fake)
    assert result.method == "rules"
