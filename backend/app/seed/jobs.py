"""Thirty-two fictional job postings.

Every record is synthetic. Company names are made up. Do not present these
as live openings from real employers.
"""

from datetime import date

SEED_JOBS: list[dict] = [
    {
        "id": 1,
        "title": "Junior AI Engineer",
        "company": "Northwind Labs",
        "category": "AI Engineer",
        "location": "Hyderabad",
        "job_type": "full-time",
        "experience_years": 0,
        "experience_level": "entry",
        "posting_date": date(2026, 1, 12),
        "required_skills": ["Python", "RAG", "FAISS", "LLM"],
        "preferred_skills": ["FastAPI", "Git"],
        "description": (
            "Entry-level AI engineer role. You will build retrieval-augmented "
            "generation (RAG) features in Python, embed support documents, and "
            "search them with FAISS for an LLM application. A mentor reviews your work."
        ),
    },
    {
        "id": 2,
        "title": "AI Engineer, Language Applications",
        "company": "Meadow AI",
        "category": "AI Engineer",
        "location": "Bengaluru",
        "job_type": "full-time",
        "experience_years": 3,
        "experience_level": "mid",
        "posting_date": date(2026, 2, 3),
        "required_skills": ["Python", "Prompt design", "Vector search"],
        "preferred_skills": ["FastAPI", "Docker"],
        "description": (
            "Mid-level role. Design Python services that call large language models, "
            "shape prompts, and store vectors for search. You will not train foundation "
            "models. The work is application code around language models."
        ),
    },
    {
        "id": 3,
        "title": "AI Agent Engineer",
        "company": "KiteStack",
        "category": "AI Engineer",
        "location": "Pune",
        "job_type": "full-time",
        "experience_years": 3,
        "experience_level": "mid",
        "posting_date": date(2026, 2, 18),
        "required_skills": ["Python", "LLM", "Tool calling", "APIs"],
        "preferred_skills": ["Pydantic", "SQL"],
        "description": (
            "Build an LLM agent in Python that chooses tools, calls internal APIs, "
            "and checks the tool result before answering. You will write validation "
            "around function arguments and handle tool failures."
        ),
    },
    {
        "id": 4,
        "title": "Senior AI Engineer, Production Systems",
        "company": "BluePeak",
        "category": "AI Engineer",
        "location": "Remote",
        "job_type": "full-time",
        "experience_years": 6,
        "experience_level": "senior",
        "posting_date": date(2026, 3, 2),
        "required_skills": ["Python", "LLM", "Kubernetes", "Evaluation"],
        "preferred_skills": ["Docker", "SQL"],
        "description": (
            "Senior role running production LLM systems. You will deploy services, "
            "watch latency and failure rates, and evaluate answer quality. The team "
            "expects you to lead design reviews for these systems."
        ),
    },
    {
        "id": 5,
        "title": "Machine Learning Engineer, Computer Vision",
        "company": "PixelForge",
        "category": "Machine Learning Engineer",
        "location": "Hyderabad",
        "job_type": "full-time",
        "experience_years": 3,
        "experience_level": "mid",
        "posting_date": date(2026, 3, 16),
        "required_skills": ["Python", "PyTorch", "Computer vision", "OpenCV"],
        "preferred_skills": ["Docker"],
        "description": (
            "Machine learning role focused on computer vision. Train and evaluate "
            "image models for object detection and classification with PyTorch and OpenCV. "
            "This team does not build chat applications."
        ),
    },
    {
        "id": 6,
        "title": "Machine Learning Engineer, Text Classification",
        "company": "Quill Data",
        "category": "Machine Learning Engineer",
        "location": "Bengaluru",
        "job_type": "full-time",
        "experience_years": 4,
        "experience_level": "mid",
        "posting_date": date(2026, 4, 1),
        "required_skills": ["Python", "NLP", "PyTorch", "Text classification"],
        "preferred_skills": ["SQL"],
        "description": (
            "Natural language processing role. Build text classification models with "
            "transformer encoders and measure precision on labeled tickets. The work is "
            "supervised NLP, not a chatbot product."
        ),
    },
    {
        "id": 7,
        "title": "Machine Learning Engineer, Recommendations",
        "company": "Harbor Analytics",
        "category": "Machine Learning Engineer",
        "location": "Chennai",
        "job_type": "full-time",
        "experience_years": 1,
        "experience_level": "entry",
        "posting_date": date(2026, 4, 14),
        "required_skills": ["Python", "SQL", "Recommender systems"],
        "preferred_skills": ["Pandas"],
        "description": (
            "Entry-level machine learning role. Build recommendation baselines, join "
            "event tables in SQL, and compare ranking metrics with a senior partner."
        ),
    },
    {
        "id": 8,
        "title": "MLOps Engineer",
        "company": "Nimbus Works",
        "category": "Machine Learning Engineer",
        "location": "Bengaluru",
        "job_type": "full-time",
        "experience_years": 6,
        "experience_level": "senior",
        "posting_date": date(2026, 4, 28),
        "required_skills": ["Python", "Docker", "MLflow", "Kubernetes"],
        "preferred_skills": ["CI/CD"],
        "description": (
            "Own MLOps and model deployment. Package training jobs, track runs in MLflow, "
            "and ship versioned models to Kubernetes. The focus is pipelines and deployment, "
            "not product copy for a chat assistant."
        ),
    },
    {
        "id": 9,
        "title": "Software Engineer",
        "company": "Copperline",
        "category": "Software Engineer",
        "location": "Mumbai",
        "job_type": "full-time",
        "experience_years": 3,
        "experience_level": "mid",
        "posting_date": date(2026, 5, 6),
        "required_skills": ["Java", "Spring Boot", "SQL"],
        "preferred_skills": ["Kafka"],
        "description": (
            "Build Java services with Spring Boot for account workflows. You will write "
            "SQL queries and unit tests for business rules. The stack is Java, not Python."
        ),
    },
    {
        "id": 10,
        "title": "Software Engineer, APIs",
        "company": "Saffron Systems",
        "category": "Software Engineer",
        "location": "Hyderabad",
        "job_type": "full-time",
        "experience_years": 1,
        "experience_level": "entry",
        "posting_date": date(2026, 5, 19),
        "required_skills": ["REST", "SQL", "Git"],
        "preferred_skills": ["Python"],
        "description": (
            "Entry-level software engineer on a backend team. You will add HTTP APIs, "
            "read and write a relational database, and review logs when a request fails."
        ),
    },
    {
        "id": 11,
        "title": "Software Engineer, Distributed Systems",
        "company": "Orbit Software",
        "category": "Software Engineer",
        "location": "Bengaluru",
        "job_type": "full-time",
        "experience_years": 7,
        "experience_level": "senior",
        "posting_date": date(2026, 6, 2),
        "required_skills": ["Java", "Kafka", "Distributed systems"],
        "preferred_skills": ["SQL"],
        "description": (
            "Senior software engineer for distributed systems. Design consumers, retries, "
            "and idempotent writes across services. The day-to-day language is Java."
        ),
    },
    {
        "id": 12,
        "title": "Software Engineer Intern",
        "company": "Lattice Studio",
        "category": "Software Engineer",
        "location": "Pune",
        "job_type": "internship",
        "experience_years": 0,
        "experience_level": "entry",
        "posting_date": date(2026, 6, 15),
        "required_skills": ["Java", "Data structures", "Git"],
        "preferred_skills": ["SQL"],
        "description": (
            "Internship on an internal tools team. You will practice data structures, "
            "fix small Java bugs, and write tests. This is not a full stack JavaScript internship."
        ),
    },
    {
        "id": 13,
        "title": "Backend Developer",
        "company": "Northwind Labs",
        "category": "Backend Developer",
        "location": "Hyderabad",
        "job_type": "full-time",
        "experience_years": 3,
        "experience_level": "mid",
        "posting_date": date(2026, 6, 28),
        "required_skills": ["Python", "FastAPI", "PostgreSQL", "REST"],
        "preferred_skills": ["Docker", "Pydantic"],
        "description": (
            "Backend role. Build FastAPI services in Python, design REST endpoints, "
            "and store data in PostgreSQL. You will write queries and migration notes "
            "for the database."
        ),
    },
    {
        "id": 14,
        "title": "Backend Developer",
        "company": "KiteStack",
        "category": "Backend Developer",
        "location": "Noida",
        "job_type": "contract",
        "experience_years": 4,
        "experience_level": "mid",
        "posting_date": date(2026, 7, 8),
        "required_skills": ["Node.js", "Express", "MongoDB", "REST"],
        "preferred_skills": ["Docker"],
        "description": (
            "Contract backend role. Ship Express APIs in Node.js and persist documents "
            "in a MongoDB database. The contract covers one product area for six months."
        ),
    },
    {
        "id": 15,
        "title": "Senior Backend Developer",
        "company": "BluePeak",
        "category": "Backend Developer",
        "location": "Bengaluru",
        "job_type": "full-time",
        "experience_years": 6,
        "experience_level": "senior",
        "posting_date": date(2026, 7, 21),
        "required_skills": ["Go", "PostgreSQL", "gRPC", "REST"],
        "preferred_skills": ["Kubernetes"],
        "description": (
            "Senior backend role. Design Go services, REST and gRPC APIs, and the "
            "PostgreSQL database behind them. You will review schema changes."
        ),
    },
    {
        "id": 16,
        "title": "Junior Backend Developer",
        "company": "Saffron Systems",
        "category": "Backend Developer",
        "location": "Hyderabad",
        "job_type": "full-time",
        "experience_years": 0,
        "experience_level": "entry",
        "posting_date": date(2026, 8, 4),
        "required_skills": ["Python", "SQL", "REST"],
        "preferred_skills": ["FastAPI", "Git"],
        "description": (
            "Entry-level backend role. Add small REST APIs in Python, write SQL against "
            "an existing database, and pair with a senior developer on code review."
        ),
    },
    {
        "id": 17,
        "title": "Python Developer",
        "company": "Copperline",
        "category": "Python Developer",
        "location": "Chennai",
        "job_type": "full-time",
        "experience_years": 3,
        "experience_level": "mid",
        "posting_date": date(2026, 8, 12),
        "required_skills": ["Python", "Django", "REST"],
        "preferred_skills": ["SQL", "Git"],
        "description": (
            "Build Django web applications in Python and expose REST endpoints for the "
            "front-end team. The product is a business portal, not a machine learning platform."
        ),
    },
    {
        "id": 18,
        "title": "Python Developer, Automation",
        "company": "Lattice Studio",
        "category": "Python Developer",
        "location": "Jaipur",
        "job_type": "full-time",
        "experience_years": 0,
        "experience_level": "entry",
        "posting_date": date(2026, 8, 20),
        "required_skills": ["Python", "Scripting", "Git"],
        "preferred_skills": ["SQL"],
        "description": (
            "Entry-level Python developer. Write scripts that clean files, call internal "
            "HTTP endpoints, and report failures. This is automation work, not model training."
        ),
    },
    {
        "id": 19,
        "title": "Python Developer, Data Pipelines",
        "company": "Harbor Analytics",
        "category": "Python Developer",
        "location": "Bengaluru",
        "job_type": "full-time",
        "experience_years": 3,
        "experience_level": "mid",
        "posting_date": date(2026, 9, 1),
        "required_skills": ["Python", "Airflow", "SQL"],
        "preferred_skills": ["Docker"],
        "description": (
            "Build batch data pipelines in Python with Airflow and SQL. You will backfill "
            "tables and alert when a task misses its window."
        ),
    },
    {
        "id": 20,
        "title": "Senior Python Developer",
        "company": "Northwind Labs",
        "category": "Python Developer",
        "location": "Hyderabad",
        "job_type": "full-time",
        "experience_years": 6,
        "experience_level": "senior",
        "posting_date": date(2026, 9, 9),
        "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
        "preferred_skills": ["Pydantic", "Redis"],
        "description": (
            "Senior Python backend role. Lead FastAPI service design, review the PostgreSQL "
            "database, and package the API in Docker. You will mentor one junior developer."
        ),
    },
    {
        "id": 21,
        "title": "Data Scientist",
        "company": "Quill Data",
        "category": "Data Scientist",
        "location": "Mumbai",
        "job_type": "full-time",
        "experience_years": 4,
        "experience_level": "mid",
        "posting_date": date(2026, 9, 16),
        "required_skills": ["Python", "Statistics", "SQL", "Experimentation"],
        "preferred_skills": ["Pandas"],
        "description": (
            "Data scientist for product experiments. Define metrics, write SQL, and "
            "explain statistical results to partner teams. The work is analysis, not "
            "production model serving."
        ),
    },
    {
        "id": 22,
        "title": "Junior Data Scientist, Text Analytics",
        "company": "Meadow AI",
        "category": "Data Scientist",
        "location": "Hyderabad",
        "job_type": "full-time",
        "experience_years": 0,
        "experience_level": "entry",
        "posting_date": date(2026, 9, 23),
        "required_skills": ["Python", "NLP", "SQL", "Pandas"],
        "preferred_skills": ["Text classification"],
        "description": (
            "Entry-level data science role in natural language processing. Label text, "
            "train simple text classification baselines, and report errors in SQL. "
            "This is an analytics role, not an agent platform."
        ),
    },
    {
        "id": 23,
        "title": "Data Scientist, Forecasting",
        "company": "Harbor Analytics",
        "category": "Data Scientist",
        "location": "Bengaluru",
        "job_type": "full-time",
        "experience_years": 6,
        "experience_level": "senior",
        "posting_date": date(2026, 10, 1),
        "required_skills": ["Python", "Time series", "Statistics"],
        "preferred_skills": ["SQL"],
        "description": (
            "Senior data scientist for demand forecasting. Build time-series models, "
            "check residuals, and explain error to planning partners."
        ),
    },
    {
        "id": 24,
        "title": "Data Scientist, Computer Vision",
        "company": "PixelForge",
        "category": "Data Scientist",
        "location": "Pune",
        "job_type": "full-time",
        "experience_years": 3,
        "experience_level": "mid",
        "posting_date": date(2026, 10, 8),
        "required_skills": ["Python", "Computer vision", "PyTorch"],
        "preferred_skills": ["SQL"],
        "description": (
            "Data scientist for computer vision. Measure object detection quality, "
            "inspect failed images, and compare PyTorch models. You will write the "
            "evaluation report, not the serving platform."
        ),
    },
    {
        "id": 25,
        "title": "Data Analyst",
        "company": "Saffron Systems",
        "category": "Data Analyst",
        "location": "Hyderabad",
        "job_type": "full-time",
        "experience_years": 0,
        "experience_level": "entry",
        "posting_date": date(2026, 10, 15),
        "required_skills": ["SQL", "Excel", "Tableau"],
        "preferred_skills": ["Python"],
        "description": (
            "Entry-level data analyst role. Write SQL, build a Tableau dashboard, "
            "and check numbers in Excel before a weekly review. Training is provided."
        ),
    },
    {
        "id": 26,
        "title": "Data Analyst",
        "company": "Quill Data",
        "category": "Data Analyst",
        "location": "Bengaluru",
        "job_type": "full-time",
        "experience_years": 3,
        "experience_level": "mid",
        "posting_date": date(2026, 10, 22),
        "required_skills": ["SQL", "Python", "Pandas", "Tableau"],
        "preferred_skills": ["Statistics"],
        "description": (
            "Data analyst role. Own SQL models, a Python pandas workflow, and the "
            "dashboard that the operations team refreshes each morning."
        ),
    },
    {
        "id": 27,
        "title": "Product Data Analyst",
        "company": "Orbit Software",
        "category": "Data Analyst",
        "location": "Mumbai",
        "job_type": "full-time",
        "experience_years": 3,
        "experience_level": "mid",
        "posting_date": date(2026, 11, 2),
        "required_skills": ["SQL", "Experimentation", "Dashboards"],
        "preferred_skills": ["Python"],
        "description": (
            "Product data analyst. Define funnels in SQL, read experiment results, "
            "and publish a dashboard for the product trio."
        ),
    },
    {
        "id": 28,
        "title": "Finance Data Analyst",
        "company": "Copperline",
        "category": "Data Analyst",
        "location": "Delhi",
        "job_type": "full-time",
        "experience_years": 7,
        "experience_level": "senior",
        "posting_date": date(2026, 11, 6),
        "required_skills": ["Excel", "SQL", "Financial modeling"],
        "preferred_skills": ["Python"],
        "description": (
            "Senior finance data analyst. Reconcile ledgers in Excel and SQL and "
            "maintain the monthly close workbook. The audience is the finance team."
        ),
    },
    {
        "id": 29,
        "title": "Full Stack Developer",
        "company": "KiteStack",
        "category": "Full Stack Developer",
        "location": "Bengaluru",
        "job_type": "full-time",
        "experience_years": 3,
        "experience_level": "mid",
        "posting_date": date(2026, 11, 10),
        "required_skills": ["React", "Node.js", "PostgreSQL", "REST"],
        "preferred_skills": ["TypeScript"],
        "description": (
            "Full stack role. Build a React interface and the Node.js API behind it, "
            "with PostgreSQL as the database. You will ship both the screen and the endpoint."
        ),
    },
    {
        "id": 30,
        "title": "Full Stack Developer",
        "company": "Northwind Labs",
        "category": "Full Stack Developer",
        "location": "Hyderabad",
        "job_type": "full-time",
        "experience_years": 1,
        "experience_level": "entry",
        "posting_date": date(2026, 11, 14),
        "required_skills": ["React", "Python", "FastAPI", "SQL"],
        "preferred_skills": ["Git"],
        "description": (
            "Entry-level full stack role. Build a React interface and a Python FastAPI "
            "backend API over SQL. You will work with a designer and a senior reviewer."
        ),
    },
    {
        "id": 31,
        "title": "Full Stack Developer Intern",
        "company": "Lattice Studio",
        "category": "Full Stack Developer",
        "location": "Pune",
        "job_type": "internship",
        "experience_years": 0,
        "experience_level": "entry",
        "posting_date": date(2026, 11, 18),
        "required_skills": ["JavaScript", "React", "HTML", "CSS"],
        "preferred_skills": ["Git"],
        "description": (
            "Full stack JavaScript internship. Build a React interface, style it with CSS, "
            "and connect it to a small API. The internship lasts three months."
        ),
    },
    {
        "id": 32,
        "title": "Senior Full Stack Developer",
        "company": "BluePeak",
        "category": "Full Stack Developer",
        "location": "Remote",
        "job_type": "full-time",
        "experience_years": 6,
        "experience_level": "senior",
        "posting_date": date(2026, 11, 20),
        "required_skills": ["TypeScript", "React", "Node.js", "AWS"],
        "preferred_skills": ["PostgreSQL"],
        "description": (
            "Senior full stack role. Lead the React interface, the TypeScript API, "
            "and the AWS deployment. You will set review standards for both sides."
        ),
    },
]
