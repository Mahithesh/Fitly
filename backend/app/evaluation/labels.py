"""Hand-labeled queries for Precision@5 and Recall@5.

relevant_ids were chosen by reading the synthetic postings. They are the
jobs a careful reader would call relevant, not the jobs a search already returned.

This is a small development set over 32 synthetic jobs. It is useful for
catching regressions. It is not a representative benchmark.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class LabeledQuery:
    query_id: str
    text: str
    relevant_ids: frozenset[int]
    why_relevant: str
    kind: str = "topic"  # topic, combination, synonym, ambiguous, or unrelated


LABELED_QUERIES: tuple[LabeledQuery, ...] = (
    LabeledQuery(
        "q01",
        "Jobs involving Python and LLMs",
        frozenset({1, 2, 3, 4}),
        "Jobs 1, 3, and 4 say LLM and Python. Job 2 says large language models and Python without the acronym.",
    ),
    LabeledQuery(
        "q02",
        "Entry-level AI roles involving RAG",
        frozenset({1}),
        "Job 1 is the entry-level AI engineer role that builds RAG.",
    ),
    LabeledQuery(
        "q03",
        "Backend roles where I can work with APIs and databases",
        frozenset({10, 13, 14, 15, 16, 20}),
        "These postings describe backend or API work against a database.",
    ),
    LabeledQuery(
        "q04",
        "Machine learning jobs involving computer vision",
        frozenset({5, 24}),
        "Job 5 is a computer vision ML engineer. Job 24 is a computer vision data scientist.",
    ),
    LabeledQuery(
        "q05",
        "Internships for full stack JavaScript",
        frozenset({31}),
        "Job 31 is the full stack JavaScript internship. Job 12 is a Java internship.",
    ),
    LabeledQuery(
        "q06",
        "Data analyst roles using SQL and dashboards",
        frozenset({25, 26, 27}),
        "Jobs 25, 26, and 27 center on SQL and dashboards. Job 28 is finance reporting.",
    ),
    LabeledQuery(
        "q07",
        "Senior engineers who can run production LLM systems",
        frozenset({4}),
        "Job 4 is the senior production LLM systems role.",
    ),
    LabeledQuery(
        "q08",
        "Python backend jobs with FastAPI",
        frozenset({13, 20, 30}),
        "Jobs 13 and 20 are Python FastAPI backend roles. Job 30 pairs FastAPI with a React UI.",
    ),
    LabeledQuery(
        "q09",
        "Entry level data science or analytics roles",
        frozenset({22, 25}),
        "Job 22 is the entry-level data scientist. Job 25 is the entry-level data analyst.",
    ),
    LabeledQuery(
        "q10",
        "Roles for someone who wants to build React interfaces and APIs",
        frozenset({29, 30, 31, 32}),
        "These are the full stack roles that build an interface and an API.",
    ),
    LabeledQuery(
        "q11",
        "MLOps and model deployment jobs",
        frozenset({8}),
        "Job 8 is the MLOps and model deployment role.",
    ),
    LabeledQuery(
        "q12",
        "Natural language processing and text classification",
        frozenset({6, 22}),
        "Job 6 and job 22 are the NLP text-classification postings.",
    ),
    LabeledQuery(
        "q13",
        "Python backend developer",
        frozenset({13, 16, 17, 20}),
        "Backend work that requires Python: FastAPI (13, 20), REST in Python (16), Django REST endpoints (17). "
        "Job 30 is full stack and job 19 is data pipelines.",
    ),
    LabeledQuery(
        "q14",
        "Machine learning engineer",
        frozenset({5, 6, 7, 8}),
        "The four postings in the Machine Learning Engineer category, MLOps (8) included.",
    ),
    LabeledQuery(
        "q15",
        "AI engineer with Python and FastAPI",
        frozenset({1, 2}),
        "AI engineer roles that list both Python and FastAPI. Jobs 3 and 4 do not mention FastAPI.",
        "combination",
    ),
    LabeledQuery(
        "q16",
        "React frontend developer",
        frozenset({29, 30, 31, 32}),
        "There is no frontend-only posting. These full stack roles all build the React interface.",
        "synonym",
    ),
    LabeledQuery(
        "q17",
        "Software engineer with SQL",
        frozenset({9, 10}),
        "Software Engineer titles that require SQL. Jobs 11 and 12 list SQL only as preferred.",
        "combination",
    ),
    LabeledQuery(
        "q18",
        "Data analyst with Tableau",
        frozenset({25, 26}),
        "The two data analyst postings that require Tableau.",
        "combination",
    ),
    LabeledQuery(
        "q19",
        "Entry-level software developer",
        frozenset({10, 12, 16, 18, 30, 31}),
        "Entry-level or internship software development roles. AI, ML, data science, and analyst roles are excluded.",
        "synonym",
    ),
    LabeledQuery(
        "q20",
        "Backend engineer with cloud experience",
        frozenset({15, 32}),
        "Ambiguous. Backend or API work with an explicit cloud platform: Kubernetes (15) or AWS deployment (32). "
        "Docker alone (13, 20) is not counted as cloud.",
        "ambiguous",
    ),
    LabeledQuery(
        "q21",
        "Java developer jobs that use Kafka",
        frozenset({9, 11}),
        "Java roles that list Kafka: required in 11, preferred in 9.",
        "combination",
    ),
    LabeledQuery(
        "q22",
        "ML engineer for NLP",
        frozenset({6}),
        "Job 6 is the machine learning engineer for text classification. Job 22 is a data scientist.",
        "synonym",
    ),
    LabeledQuery(
        "q23",
        "Artificial intelligence engineer building LLM agents",
        frozenset({3}),
        "Job 3 is the only agent role. The other AI engineer roles do not build agents.",
        "synonym",
    ),
    LabeledQuery(
        "q24",
        "Server-side developer building REST APIs",
        frozenset({10, 13, 14, 15, 16, 17}),
        "Server-side means backend. These roles build REST or HTTP APIs on the server.",
        "synonym",
    ),
    LabeledQuery(
        "q25",
        "Engineer jobs in Hyderabad",
        frozenset({1, 5, 10}),
        "Ambiguous. Labels follow the literal title: postings titled Engineer located in Hyderabad.",
        "ambiguous",
    ),
    LabeledQuery(
        "q26",
        "Registered nurse for night shifts",
        frozenset(),
        "No posting is a nursing job. Precision is 0 for every system; recall is undefined and skipped.",
        "unrelated",
    ),
)


# The labels judge the query alone, so the main hybrid run gives each query a
# profile built only from what the query says (see query_profile). This fixed
# person is used for a second run that checks how far a profile that
# disagrees with the query can pull results away from it.
EVALUATION_PROFILE = {
    "name": "Evaluation Candidate",
    "skills": ["Python", "SQL", "FastAPI", "Git"],
    "education": "B.Tech CSE, in progress",
    "experience": "A short internship that added one FastAPI endpoint.",
    "projects": ["A small Python service that reads a SQLite file"],
    "preferred_roles": ["AI Engineer", "Python Developer"],
    "preferred_location": "Hyderabad",
    "job_type_preference": "full-time",
}


def query_profile(text: str) -> dict:
    """A profile holding only the skills and roles the query names.

    Skills come from the fixed vocabulary in app.sources.skills and roles from
    the taxonomy in app.services.roles. Nothing is chosen by hand per query.
    """
    from app.services.roles import role_label, roles_in
    from app.sources.skills import skills_in

    return {
        "name": "Query-only candidate",
        "skills": skills_in(text),
        "education": "",
        "experience": "",
        "projects": [],
        "preferred_roles": [role_label(role_id) for role_id in roles_in(text)],
        "preferred_location": "",
        "job_type_preference": "",
    }
