"""Find known skill names in posting text.

Google Jobs listings have no skills field. To give the skill-gap view and
the hybrid formula something to compare, this module looks for whole-word
matches of a fixed vocabulary. It finds only names on this list, it can
miss skills written differently, and jobs filled this way are flagged with
skills_inferred so the UI can say so.
"""

import re

SKILL_VOCABULARY = [
    # Software and data
    "Python", "Java", "JavaScript", "TypeScript", "C++", "C#", "Kotlin", "Swift", "PHP", "Ruby",
    "Golang", "Rust", "Scala", "SQL", "MySQL", "PostgreSQL", "MongoDB", "Redis", "NoSQL",
    "HTML", "CSS", "React", "Angular", "Vue.js", "Node.js", "Next.js", "Django", "Flask",
    "FastAPI", "Spring Boot", ".NET", "REST API", "GraphQL", "Microservices",
    "AWS", "Azure", "Google Cloud", "Docker", "Kubernetes", "Terraform", "Linux", "Git",
    "CI/CD", "Jenkins", "DevOps",
    "Machine learning", "Deep learning", "NLP", "Computer vision", "LLM", "RAG",
    "TensorFlow", "PyTorch", "scikit-learn", "Pandas", "NumPy", "OpenCV",
    "Data analysis", "Data visualization", "Statistics", "Power BI", "Tableau", "Looker",
    "Excel", "Advanced Excel", "VBA", "ETL", "Spark", "Hadoop", "Airflow", "Snowflake",
    "Selenium", "TestNG", "Cypress", "Manual testing", "Automation testing", "JIRA",
    "Android", "iOS", "Flutter", "React Native", "Salesforce", "SAP", "ServiceNow",
    "Cybersecurity", "Networking",
    # Design and media
    "Figma", "Adobe XD", "Photoshop", "Illustrator", "InDesign", "After Effects",
    "Premiere Pro", "CorelDRAW", "Canva", "Blender", "AutoCAD", "SolidWorks", "Revit",
    "UI design", "UX design", "Typography", "Video editing", "Motion graphics", "Branding",
    # Business, sales, and operations
    "Communication", "Negotiation", "Lead generation", "Cold calling", "CRM",
    "Customer service", "Client relationship", "B2B sales", "Business development",
    "Digital marketing", "SEO", "SEM", "Google Ads", "Social media marketing",
    "Content writing", "Copywriting", "Email marketing", "Market research",
    "Project management", "Agile", "Scrum", "Stakeholder management",
    "Recruitment", "Payroll", "HR operations", "Onboarding",
    # Finance and accounting
    "Accounting", "Tally", "GST", "TDS", "Bookkeeping", "Financial analysis",
    "Financial modeling", "Auditing", "Taxation", "Accounts payable", "Accounts receivable",
    "Reconciliation", "QuickBooks", "Zoho Books",
    # Healthcare
    "Patient care", "Nursing", "ICU", "BLS", "ACLS", "Phlebotomy", "Medical coding",
    "Pharmacovigilance", "Clinical research", "EMR",
    # Logistics, operations, and trades
    "Inventory management", "Supply chain", "Logistics", "Procurement", "Warehouse management",
    "Quality control", "Six Sigma", "PLC", "Electrical maintenance", "Welding",
    # Languages
    "English", "Hindi", "Tamil", "Telugu", "Kannada", "Malayalam", "Marathi", "Bengali",
]

_PATTERNS = [
    (skill, re.compile(r"(?<![A-Za-z0-9+#.])" + re.escape(skill) + r"(?![A-Za-z0-9+#])", re.IGNORECASE))
    for skill in SKILL_VOCABULARY
]


def skills_in(text: str) -> list[str]:
    """Vocabulary skills that appear in text, in vocabulary order."""
    if not text:
        return []
    return [skill for skill, pattern in _PATTERNS if pattern.search(text)]
