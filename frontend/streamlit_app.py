"""Streamlit client for the Fitly API.

The browser talks to Streamlit. Streamlit talks to FastAPI.
This file does not import the ranking code.
"""

import html
import os
from datetime import date
from pathlib import Path

import httpx
import streamlit as st

API_BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
ASSETS = Path(__file__).parent / "assets"
RESULT_LIMIT = 20

POPULAR = ["Graphic designer", "Nurse", "Data analyst", "Python developer", "Accountant", "Sales executive"]
SOURCE_NAMES = {"jobsforce_india": "JobsForce India", "google_jobs": "Google Jobs"}
SORT_OPTIONS = {"Best match": "semantic", "Best for my profile": "hybrid"}
SCORE_NOTE = (
    "Match compares each posting with your search, and with your profile when you sort by it. "
    "It is a guide for ordering results, not a prediction of getting hired."
)
TOOL_PHRASES = {
    "search_jobs": "Searched open jobs",
    "recommend_jobs": "Found jobs for your profile",
    "get_job_details": "Opened a job posting",
    "analyze_skill_gap": "Compared your skills with a job",
    "get_candidate_profile": "Read your profile",
}
AVATAR_GRADIENTS = [
    ("#6d5cf5", "#a78bfa"),
    ("#0ea5e9", "#6366f1"),
    ("#10b981", "#0ea5e9"),
    ("#f59e0b", "#ef4444"),
    ("#ec4899", "#8b5cf6"),
    ("#14b8a6", "#22c55e"),
]
SEARCH_ICON = (
    '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>'
)

st.set_page_config(page_title="Fitly", page_icon=str(ASSETS / "mark.svg"), layout="wide")


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        .stApp {
          color-scheme: light; color: #252147;
          background:
            radial-gradient(720px 380px at 8% -8%, rgba(109, 92, 245, 0.16), transparent 70%),
            radial-gradient(640px 360px at 96% 0%, rgba(14, 165, 233, 0.12), transparent 70%),
            radial-gradient(560px 300px at 60% 18%, rgba(192, 86, 232, 0.07), transparent 70%),
            #f6f6fb;
        }
        [data-testid="stHeader"] {
          background: rgba(255, 255, 255, 0.72); backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
          border-bottom: 1px solid rgba(227, 226, 238, 0.8);
          color: #4c3fd6;
        }
        [data-testid="stHeader"] button { color: #5b4cf0 !important; }
        [data-testid="stHeader"] button svg { color: inherit; }
        [data-testid="stTopNavLink"], [data-testid="stTopNavLink"] * {
          color: #4c3fd6 !important;
        }
        [data-testid="stTopNavLink"][aria-current="page"] {
          background: rgba(109, 92, 245, 0.12) !important; border-radius: 12px;
        }
        [data-testid="stTopNavLink"]:hover {
          background: rgba(109, 92, 245, 0.08) !important; border-radius: 12px;
        }
        [data-testid="stMainBlockContainer"] { max-width: 1040px; padding-top: 4.6rem; padding-bottom: 3rem; }
        [data-testid="stMain"] h1, [data-testid="stMain"] h2, [data-testid="stMain"] h3 {
          color: #4c3fd6 !important;
        }

        /* Buttons */
        button[data-testid^="stBaseButton"], a[data-testid^="stBaseLinkButton"] { font-weight: 600; transition: all 0.18s ease; }
        button[data-testid^="stBaseButton-primary"], a[data-testid="stBaseLinkButton-primary"],
        .stMain a[data-testid="stPageLink-NavLink"] {
          background: linear-gradient(135deg, #6d5cf5 0%, #8b5cf6 55%, #b65ae6 100%); border: 0; color: #fff;
          box-shadow: 0 6px 18px -6px rgba(109, 92, 245, 0.65);
        }
        button[data-testid^="stBaseButton-primary"]:hover, a[data-testid="stBaseLinkButton-primary"]:hover,
        .stMain a[data-testid="stPageLink-NavLink"]:hover {
          transform: translateY(-1px); box-shadow: 0 10px 24px -8px rgba(109, 92, 245, 0.75); color: #fff;
        }
        button[data-testid^="stBaseButton-primary"]:disabled {
          background: #ebe9f6; color: #a3a1bd; box-shadow: none; transform: none; cursor: not-allowed;
        }
        .stMain a[data-testid="stPageLink-NavLink"] { display: inline-flex; width: auto; border-radius: 999px; padding: 0.45rem 1.1rem; }
        .stMain a[data-testid="stPageLink-NavLink"] * { color: #fff !important; font-weight: 600; }
        button[data-testid^="stBaseButton-secondary"], a[data-testid="stBaseLinkButton-secondary"] {
          background: #fff; border: 1px solid #e3e2ee; color: #16152b;
        }
        button[data-testid^="stBaseButton-secondary"]:hover, a[data-testid="stBaseLinkButton-secondary"]:hover {
          border-color: #c9c4f5; color: #5b4cf0; background: #fbfaff;
        }
        .stApp button[data-variant="pills"] {
          background: #fff !important; border: 1px solid #d9d4fb !important; border-radius: 999px !important;
          color: #4c3fd6 !important; box-shadow: 0 1px 2px rgba(64, 48, 180, 0.08);
        }
        .stApp button[data-variant="pills"] * { color: #4c3fd6 !important; }
        .stApp button[data-variant="pills"]:hover {
          background: #f5f3ff !important; border-color: #a9a0f4 !important;
        }
        .stApp button[data-variant="pills"][aria-checked="true"] {
          background: #eeebff !important; border-color: #8b7cf8 !important;
        }

        /* Inputs: one border, on Streamlit's wrapper */
        div[data-baseweb="input"], div[data-baseweb="textarea"], div[data-baseweb="select"] > div,
        [data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"],
        [data-testid="stSelectbox"] [role="group"] {
          background: #fff !important; border: 1px solid #e3e2ee !important; border-radius: 14px !important;
          box-shadow: none !important; transition: border-color 0.15s ease, box-shadow 0.15s ease;
        }
        div[data-baseweb="input"]:focus-within, div[data-baseweb="textarea"]:focus-within,
        div[data-baseweb="select"] > div:focus-within, [data-testid="stTextInputRootElement"]:focus-within,
        [data-testid="stTextAreaRootElement"]:focus-within, [data-testid="stSelectbox"] [role="group"]:focus-within {
          border-color: #8b7cf8 !important; box-shadow: 0 0 0 4px rgba(109, 92, 245, 0.14) !important;
        }
        div[data-baseweb="input"] > div, div[data-baseweb="input"] input, div[data-baseweb="textarea"] textarea,
        [data-testid="stTextInputField"], [data-testid="stTextAreaRootElement"] textarea,
        [data-testid="stSelectbox"] input[role="combobox"] {
          background: transparent !important; border: 0 !important; border-radius: 0 !important; box-shadow: none !important;
          color: #252147 !important; caret-color: #5b4cf0;
        }
        [data-testid="stTextInputField"]::placeholder, [data-testid="stTextAreaRootElement"] textarea::placeholder {
          color: #77758d !important; opacity: 1;
        }
        [data-testid="stForm"] { border: 0; padding: 0; }
        [data-testid="stMultiSelectTagsContainer"] [data-tag] {
          background: #fff !important; color: #4c3fd6 !important; border: 1px solid #d9d4fb; border-radius: 999px !important;
          font-weight: 600; box-shadow: 0 1px 2px rgba(64, 48, 180, 0.08);
        }
        [data-testid="stMultiSelectTagsContainer"] [data-tag] * { color: #4c3fd6 !important; }
        [data-testid="stWidgetLabel"] p { font-weight: 600; font-size: 0.86rem; color: #4a4868; }

        /* Surfaces */
        .st-key-searchbar, .st-key-upload-box, .st-key-profile-form, .st-key-profile-background, .st-key-profile-summary {
          background: rgba(255, 255, 255, 0.86); border: 1px solid #ebeaf4; border-radius: 24px;
          padding: 1.1rem 1.2rem 1.2rem; box-shadow: 0 24px 48px -28px rgba(40, 32, 120, 0.28);
          backdrop-filter: blur(8px);
        }
        .st-key-upload-box { border: 1.5px dashed #cfcaf6; background: linear-gradient(180deg, #fbfaff, #ffffff); }
        [data-testid="stFileUploaderDropzone"] { background: #f5f3ff; border-radius: 16px; }

        /* Hero and page headers */
        .jm-eyebrow {
          display: inline-flex; align-items: center; gap: 0.45rem; padding: 0.28rem 0.75rem; border-radius: 999px;
          background: rgba(109, 92, 245, 0.09); color: #5b4cf0; font-size: 0.8rem; font-weight: 700; margin-bottom: 0.9rem;
        }
        .jm-eyebrow i { width: 7px; height: 7px; border-radius: 50%; background: #22c55e; box-shadow: 0 0 0 3px rgba(34, 197, 94, 0.2); }
        .jm-hero { color: #4c3fd6; font-size: clamp(2.3rem, 5vw, 3.5rem); font-weight: 800; line-height: 1.04; letter-spacing: -0.045em; margin: 0 0 0.7rem; }
        .jm-grad { display: inline-block; background: linear-gradient(110deg, #5b4cf0 10%, #b65ae6 60%, #0ea5e9 100%); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; color: transparent; }
        .jm-title { color: #4c3fd6; font-size: 2.2rem; font-weight: 800; letter-spacing: -0.04em; line-height: 1.1; margin: 0 0 0.4rem; }
        .jm-lede { color: #5f5d7a; font-size: 1.06rem; max-width: 38rem; margin-bottom: 1.5rem; line-height: 1.55; }

        /* Job cards */
        [class*="st-key-job-"] {
          background: #fff; border: 1px solid #ebeaf4; border-radius: 22px; padding: 1.15rem 1.25rem 0.95rem;
          box-shadow: 0 1px 2px rgba(22, 21, 43, 0.04); transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
        }
        [class*="st-key-job-"]:hover {
          transform: translateY(-2px); border-color: #d9d4fa; box-shadow: 0 18px 40px -22px rgba(64, 48, 180, 0.35);
        }
        [class*="st-key-actions-"] { padding-left: 64px; }
        .jm-card { display: grid; grid-template-columns: 48px 1fr auto; gap: 1rem; align-items: start; }
        .jm-avatar {
          width: 48px; height: 48px; border-radius: 14px; display: grid; place-items: center;
          color: #fff; font-weight: 800; font-size: 0.95rem; letter-spacing: 0.02em;
        }
        .jm-job { font-size: 1.14rem; font-weight: 700; letter-spacing: -0.02em; line-height: 1.3; margin: 0.05rem 0 0.15rem; color: #16152b; }
        .jm-meta { color: #6b6987; font-size: 0.9rem; }
        .jm-ring {
          --p: 0; width: 60px; height: 60px; border-radius: 50%; display: grid; place-items: center;
          background: conic-gradient(#6d5cf5 calc(var(--p) * 1%), #efeef8 0);
        }
        .jm-ring span {
          width: 48px; height: 48px; border-radius: 50%; background: #fff; display: grid; place-items: center;
          font-weight: 800; font-size: 1.02rem; color: #16152b;
        }
        .jm-ring-label { text-align: center; color: #8d8ba6; font-size: 0.66rem; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase; margin-top: 0.3rem; }
        .chip-row { display: flex; flex-wrap: wrap; gap: 0.38rem; margin-top: 0.65rem; }
        .chip { border-radius: 999px; padding: 0.2rem 0.65rem; font-size: 0.77rem; font-weight: 600; background: #f3f2f9; color: #4a4868; }
        .chip.ok { background: #e8f8f0; color: #0f7a4a; }
        .chip.ok::before { content: "✓ "; }
        .chip.miss { background: #fdeeee; color: #b42318; }
        .chip.pay { background: #fff5e6; color: #a15c07; }
        .chip.src { background: #eeebff; color: #4c3fd6; }

        .jm-summary { display: flex; align-items: baseline; gap: 0.6rem; margin: 1.6rem 0 0.8rem; font-size: 1.05rem; }
        .jm-summary b { font-weight: 800; }
        .jm-summary small { color: #8d8ba6; font-size: 0.85rem; }
        .jm-note, .jm-footer { color: #8d8ba6; font-size: 0.8rem; line-height: 1.5; }
        .jm-note { margin-top: 1.2rem; }
        .jm-footer { text-align: center; margin-top: 3rem; padding-top: 1.2rem; border-top: 1px solid #ebeaf4; }

        .jm-empty {
          background: rgba(255, 255, 255, 0.7); border: 1px solid #ebeaf4; border-radius: 24px;
          padding: 2.6rem 1.4rem; text-align: center; color: #6b6987; margin: 1.4rem 0 1rem;
        }
        .jm-empty-icon {
          width: 56px; height: 56px; margin: 0 auto 0.9rem; border-radius: 18px; display: grid; place-items: center;
          background: linear-gradient(135deg, #efeaff, #e0f2fe); color: #5b4cf0;
        }
        .jm-empty b { display: block; font-size: 1.15rem; font-weight: 700; color: #16152b; margin-bottom: 0.3rem; }
        .jm-section { color: #8d8ba6; font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em; text-transform: uppercase; margin: 1.2rem 0 0.1rem; }
        .jm-card-title { font-weight: 700; font-size: 1.02rem; margin-bottom: 0.15rem; }
        .jm-card-sub { color: #6b6987; font-size: 0.88rem; margin-bottom: 0.7rem; }

        div[data-testid="stMetric"] {
          background: #fff; border: 1px solid #ebeaf4; border-radius: 20px; padding: 1rem 1.1rem 0.8rem;
          box-shadow: 0 18px 40px -30px rgba(64, 48, 180, 0.35);
        }
        div[data-testid="stChatMessage"] { background: #fff; border: 1px solid #ebeaf4; border-radius: 20px; padding: 0.9rem 1rem; }
        [data-testid="stDialog"] [role="dialog"] { border-radius: 24px; }
        .st-key-prompts button { justify-content: flex-start; text-align: left; border-radius: 18px !important; padding: 0.85rem 1rem; height: 100%; }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ---------- API helpers ----------


def request(method: str, path: str, *, quiet: bool = False, **kwargs) -> httpx.Response | None:
    try:
        return httpx.request(method, f"{API_BASE_URL}{path}", timeout=180, **kwargs)
    except httpx.HTTPError:
        if not quiet:
            st.error("We can't reach Fitly right now. Please try again in a moment.")
        return None


def show_error(response: httpx.Response) -> None:
    try:
        detail = response.json().get("detail", "")
    except Exception:
        detail = ""
    if response.status_code == 502:
        st.error("Job sites aren't responding right now. Please try again in a minute.")
    elif response.status_code == 503:
        st.error("This feature isn't available right now.")
    elif response.status_code in {400, 404} and isinstance(detail, str) and detail:
        st.warning(detail)
    else:
        st.error("Something went wrong. Please try again.")


def esc(value: object) -> str:
    return html.escape(str(value))


def chips(items: list[str], kind: str = "") -> str:
    return "".join(f'<span class="chip {kind}">{esc(item)}</span>' for item in items if item)


def posted(value: str | None) -> str:
    try:
        days = (date.today() - date.fromisoformat(str(value)[:10])).days
    except ValueError:
        return ""
    if days <= 0:
        return "Posted today"
    if days == 1:
        return "Posted yesterday"
    if days < 30:
        return f"Posted {days} days ago"
    return "Posted over a month ago"


def source_label(job: dict) -> str:
    source = SOURCE_NAMES.get(job.get("source"), "")
    publisher = job.get("publisher") or source
    return publisher if publisher == source or not source else f"via {publisher}"


def page_header(title: str, lede: str) -> None:
    st.markdown(f'<div class="jm-title">{esc(title)}</div><div class="jm-lede">{esc(lede)}</div>', unsafe_allow_html=True)


def empty_state(title: str, body: str) -> None:
    st.markdown(
        f'<div class="jm-empty"><div class="jm-empty-icon">{SEARCH_ICON}</div><b>{esc(title)}</b>{esc(body)}</div>',
        unsafe_allow_html=True,
    )


def footer() -> None:
    st.markdown(
        '<div class="jm-footer">Jobs from JobsForce India and Google Jobs. You apply on the original site.</div>',
        unsafe_allow_html=True,
    )


# ---------- Job cards ----------


def match_score(hit: dict) -> int | None:
    score = hit.get("overall_score")
    if score is None:
        score = hit.get("semantic_score")
    return None if score is None else max(0, min(100, round(score * 100)))


def avatar(name: str) -> str:
    words = [word for word in name.replace("(", " ").split() if word[:1].isalnum()]
    initials = "".join(word[0] for word in words[:2]).upper() or "•"
    start, end = AVATAR_GRADIENTS[sum(map(ord, name)) % len(AVATAR_GRADIENTS)]
    return f'<div class="jm-avatar" style="background:linear-gradient(135deg,{start},{end})">{esc(initials)}</div>'


def job_card(hit: dict, prefix: str) -> None:
    job = hit["job"]
    score = match_score(hit)
    tags = [job.get("job_type", "").replace("unspecified", "").capitalize()]
    if job.get("experience_level") not in {None, "", "unspecified"}:
        tags.append(f"{job['experience_level'].capitalize()} level")
    matched = hit.get("matched_skills") or []
    missing = hit.get("missing_skills") or []
    skills = chips(matched[:5], "ok") + chips(missing[:4], "miss") if matched or missing else chips((job.get("required_skills") or [])[:6])
    meta = " · ".join(part for part in (job.get("company"), job.get("location"), posted(job.get("posting_date"))) if part)
    ring = "" if score is None else f'<div><div class="jm-ring" style="--p:{score}"><span>{score}</span></div><div class="jm-ring-label">Match</div></div>'
    labels = chips([source_label(job)], "src") + chips([job.get("salary_label") or ""], "pay") + chips(tags)
    skill_row = f'<div class="chip-row">{skills}</div>' if skills else ""

    with st.container(key=f"job-{prefix}-{job['id']}"):
        st.markdown(
            f'<div class="jm-card">{avatar(job.get("company") or job["title"])}'
            f'<div><div class="jm-job">{esc(job["title"])}</div><div class="jm-meta">{esc(meta)}</div>'
            f'<div class="chip-row">{labels}</div>{skill_row}</div>{ring}</div>',
            unsafe_allow_html=True,
        )
        with st.container(key=f"actions-{prefix}-{job['id']}", horizontal=True, gap="small"):
            apply_url = job.get("apply_url") or job.get("source_url")
            if apply_url:
                st.link_button("Apply", apply_url, type="primary", icon=":material/arrow_outward:")
            if st.button("Details", key=f"details-{prefix}-{job['id']}"):
                job_dialog(hit)


@st.dialog("Job details", width="large")
def job_dialog(hit: dict) -> None:
    job = hit["job"]
    meta = " · ".join(part for part in (job.get("company"), job.get("location"), posted(job.get("posting_date"))) if part)
    st.markdown(
        f'<div class="jm-card" style="grid-template-columns:48px 1fr">{avatar(job.get("company") or job["title"])}'
        f'<div><div class="jm-job" style="font-size:1.45rem">{esc(job["title"])}</div><div class="jm-meta">{esc(meta)}</div>'
        f'<div class="chip-row">{chips([source_label(job)], "src")}{chips([job.get("salary_label") or ""], "pay")}</div></div></div>',
        unsafe_allow_html=True,
    )

    profile = request("GET", "/profile", quiet=True)
    if profile is not None and profile.status_code == 200 and job.get("required_skills"):
        gap = request("POST", "/skill-gap", json={"job_id": job["id"]}, quiet=True)
        if gap is not None and gap.status_code == 200:
            body = gap.json()
            have, total = len(body["matched_skills"]), len(body["matched_skills"]) + len(body["missing_skills"])
            st.markdown(f'<div class="jm-section">Your fit · {have} of {total} required skills</div>', unsafe_allow_html=True)
            st.progress(have / total if total else 0.0)
            st.markdown(
                f'<div class="chip-row" style="margin-top:0">{chips(body["matched_skills"], "ok")}{chips(body["missing_skills"], "miss")}</div>',
                unsafe_allow_html=True,
            )
    else:
        st.markdown('<div class="jm-section">Skills</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="chip-row">{chips(job.get("required_skills") or []) or "Not listed"}</div>', unsafe_allow_html=True)
    if job.get("preferred_skills"):
        st.markdown('<div class="jm-section">Nice to have</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="chip-row">{chips(job["preferred_skills"])}</div>', unsafe_allow_html=True)

    st.markdown('<div class="jm-section">About the role</div>', unsafe_allow_html=True)
    with st.container(height=280, border=False):
        st.text(job.get("description") or "No description provided.")

    with st.container(horizontal=True, gap="small"):
        if job.get("apply_url"):
            st.link_button("Apply", job["apply_url"], type="primary", icon=":material/arrow_outward:")
        if job.get("source_url"):
            st.link_button("View posting", job["source_url"])


def results_summary(body: dict, what: str) -> None:
    count = len(body["results"])
    ok = [source["label"] for source in body["sources"] if source["status"] == "ok" and source["candidates"]]
    where = f" in {body['location']}" if body.get("location") else ""
    sources = f"from {' and '.join(ok)}" if ok else ""
    st.markdown(
        f'<div class="jm-summary"><span><b>{count} jobs</b> {esc(what)}{esc(where)}</span><small>{esc(sources)}</small></div>',
        unsafe_allow_html=True,
    )
    if body.get("ranking") == "keyword":
        st.warning("Embedding-based ranking is unavailable; these results are ranked by keyword matches.")
    if any(source["status"] == "failed" for source in body["sources"]):
        down = ", ".join(source["label"] for source in body["sources"] if source["status"] == "failed")
        st.caption(f"{down} didn't respond, so results may be incomplete.")


def show_results(body: dict, prefix: str, what: str) -> None:
    results_summary(body, what)
    if not body["results"]:
        empty_state("No open jobs found", "Try a broader title, fewer words, or another city.")
        return
    for hit in body["results"]:
        job_card(hit, prefix)
    st.markdown(f'<div class="jm-note">{esc(SCORE_NOTE)}</div>', unsafe_allow_html=True)


# ---------- Pages ----------


def run_popular(term: str) -> None:
    st.session_state.query = term
    st.session_state.run_search = True


def page_search() -> None:
    st.markdown(
        '<div class="jm-eyebrow"><i></i>Live openings across India</div>'
        '<div class="jm-hero">Find work that<br><span class="jm-grad">fits you.</span></div>'
        '<div class="jm-lede">Open roles from LinkedIn, Naukri, Indeed and more, ranked by how well they match what you want.</div>',
        unsafe_allow_html=True,
    )
    st.session_state.setdefault("query", "")
    with st.container(key="searchbar"):
        with st.form("search", border=False):
            fields = st.columns([3, 1.5, 1.6, 1], vertical_alignment="bottom")
            fields[0].text_input("What", key="query", placeholder="Job title or skill, e.g. graphic designer")
            fields[1].text_input("Where", key="city", placeholder="Anywhere in India")
            fields[2].selectbox("Sort by", list(SORT_OPTIONS), key="sort")
            submitted = fields[3].form_submit_button("Search", type="primary", icon=":material/search:", width="stretch")
        st.pills("Popular", POPULAR, key="popular", on_change=lambda: run_popular(st.session_state.popular or ""), label_visibility="collapsed")

    if (submitted or st.session_state.pop("run_search", False)) and st.session_state.query.strip():
        payload = {
            "query": st.session_state.query.strip(),
            "location": st.session_state.get("city", "").strip(),
            "limit": RESULT_LIMIT,
            "ranking": SORT_OPTIONS[st.session_state.sort],
        }
        with st.spinner("Searching jobs..."):
            response = request("POST", "/search/live", json=payload)
        if response is None:
            return
        if response.status_code >= 400:
            show_error(response)
            if response.status_code == 400 and payload["ranking"] == "hybrid":
                st.page_link(PROFILE_PAGE, label="Add your resume", icon=":material/upload_file:")
            return
        st.session_state.search_results = response.json()

    body = st.session_state.get("search_results")
    if body is None:
        empty_state("Search any role", "Type a job title or skill, or pick a popular search.")
        return
    show_results(body, "s", f'for "{body["query"]}"')


def page_for_you() -> None:
    page_header("Jobs for you", "Picked from today's openings using the roles and skills on your profile.")
    profile = request("GET", "/profile", quiet=True)
    if profile is None or profile.status_code != 200:
        empty_state("Add your resume to see jobs for you", "We'll read your skills and target roles from it.")
        st.page_link(PROFILE_PAGE, label="Upload resume", icon=":material/upload_file:")
        return
    saved = profile.json()
    with st.container(key="profile-summary"):
        top = st.columns([5, 1], vertical_alignment="center")
        roles = ", ".join(saved.get("preferred_roles", [])) or "Your skills"
        top[0].markdown(
            f'<div class="jm-section" style="margin-top:0">Based on</div><div class="jm-card-title">{esc(roles)}</div>'
            f'<div class="chip-row" style="margin-top:0.4rem">{chips(saved.get("skills", [])[:8])}</div>',
            unsafe_allow_html=True,
        )
        refresh = top[1].button("Refresh", icon=":material/refresh:", width="stretch")

    if refresh or "for_you_results" not in st.session_state:
        with st.spinner("Finding jobs for you..."):
            response = request("POST", "/recommendations", json={"limit": RESULT_LIMIT})
        if response is None:
            return
        if response.status_code >= 400:
            show_error(response)
            return
        st.session_state.for_you_results = response.json()
    show_results(st.session_state.for_you_results, "r", f'matching "{st.session_state.for_you_results["query"]}"')


JOB_TYPES = ["any", "full-time", "internship", "contract"]


def fill_profile_fields(profile: dict) -> None:
    st.session_state.pf_name = profile.get("name", "")
    st.session_state.pf_skills = list(profile.get("skills", []))
    st.session_state.pf_roles = list(profile.get("preferred_roles", []))
    st.session_state.pf_location = profile.get("preferred_location", "")
    st.session_state.pf_job_type = profile.get("job_type_preference", "any")
    st.session_state.pf_education = profile.get("education", "")
    st.session_state.pf_experience = profile.get("experience", "")
    st.session_state.pf_projects = "\n".join(profile.get("projects", []))


def page_profile() -> None:
    page_header("Your profile", "Upload your resume and we'll fill this in. Check the details, then save.")
    if "pf_name" not in st.session_state:
        current = request("GET", "/profile", quiet=True)
        fill_profile_fields(current.json() if current is not None and current.status_code == 200 else {})

    with st.container(key="upload-box"):
        st.markdown(
            '<div class="jm-card-title">Import from resume</div><div class="jm-card-sub">PDF, Word, or text file up to 5 MB.</div>',
            unsafe_allow_html=True,
        )
        upload_col, action_col = st.columns([3, 1], vertical_alignment="bottom")
        resume = upload_col.file_uploader("Resume", type=["pdf", "docx", "txt"], label_visibility="collapsed")
        without_ai = action_col.toggle("Read without AI", help="Uses a simpler reader. Your resume text is not sent to an AI service.")
        if action_col.button("Import resume", type="primary", icon=":material/auto_awesome:", disabled=resume is None, width="stretch"):
            with st.spinner("Reading your resume..."):
                response = request(
                    "POST",
                    "/profile/resume",
                    params={"method": "rules" if without_ai else "auto"},
                    files={"file": (resume.name, resume.getvalue(), resume.type or "application/octet-stream")},
                )
            if response is None:
                return
            if response.status_code >= 400:
                show_error(response)
                return
            body = response.json()
            fill_profile_fields(body["profile"])
            st.session_state.resume_missing = [w for w in body["warnings"] if not w.lower().startswith("gemini")]
            st.session_state.resume_imported = True
            st.rerun()

    if st.session_state.pop("resume_imported", False):
        st.toast("Resume imported. Review the details below.", icon=":material/check_circle:")
    for warning in st.session_state.get("resume_missing", []):
        st.info(warning, icon=":material/info:")

    st.space("small")
    with st.container(key="profile-form"):
        st.markdown(
            '<div class="jm-card-title">What you want</div>'
            '<div class="jm-card-sub">Your target roles and skills decide which jobs you see and how they are ranked.</div>',
            unsafe_allow_html=True,
        )
        st.text_input("Full name", key="pf_name")
        st.multiselect(
            "Target roles",
            st.session_state.pf_roles,
            key="pf_roles",
            accept_new_options=True,
            placeholder="Type a job title, e.g. Machine Learning Engineer, and press Enter",
            help="Use job titles. The first one is what we search job sites for.",
        )
        st.multiselect(
            "Skills",
            st.session_state.pf_skills,
            key="pf_skills",
            accept_new_options=True,
            placeholder="Type a skill and press Enter",
        )

    st.space("small")
    with st.container(key="profile-background"):
        st.markdown(
            '<div class="jm-card-title">Background</div>'
            '<div class="jm-card-sub">Saved with your profile for the assistant to read. These do not change the match score.</div>',
            unsafe_allow_html=True,
        )
        left, right = st.columns(2)
        left.text_input("Preferred city", key="pf_location")
        right.selectbox("Job type", JOB_TYPES, key="pf_job_type", format_func=lambda value: "Any" if value == "any" else value.capitalize())
        left.text_area("Education", key="pf_education", height=130)
        right.text_area("Experience", key="pf_experience", height=130)
        st.text_area("Projects", key="pf_projects", height=110, placeholder="One project per line")
        save = st.button("Save profile", type="primary", icon=":material/check:")

    if save:
        payload = {
            "name": st.session_state.pf_name.strip(),
            "skills": [part.strip() for part in st.session_state.pf_skills if part.strip()],
            "education": st.session_state.pf_education,
            "experience": st.session_state.pf_experience,
            "projects": [line.strip() for line in st.session_state.pf_projects.splitlines() if line.strip()],
            "preferred_roles": [part.strip() for part in st.session_state.pf_roles if part.strip()],
            "preferred_location": st.session_state.pf_location,
            "job_type_preference": st.session_state.pf_job_type,
        }
        if not payload["name"]:
            st.warning("Add your name before saving.")
            return
        response = request("POST", "/profile", json=payload)
        if response is None:
            return
        if response.status_code >= 400:
            show_error(response)
            return
        st.session_state.pop("resume_missing", None)
        st.session_state.pop("for_you_results", None)
        st.toast("Profile saved.", icon=":material/check_circle:")


def page_assistant() -> None:
    page_header("Ask Fitly", "Ask for jobs, compare roles, or find out which skills you're missing.")
    st.session_state.setdefault("messages", [])
    if not st.session_state.messages:
        prompts = [
            (":material/travel_explore:", "Find graphic designer jobs in Pune"),
            (":material/person_search:", "Recommend jobs for my profile"),
            (":material/school:", "Remote data analyst jobs for freshers"),
        ]
        with st.container(key="prompts"):
            for column, (icon, prompt) in zip(st.columns(3), prompts):
                if column.button(prompt, icon=icon, width="stretch"):
                    st.session_state.pending_prompt = prompt
                    st.rerun()
    for number, message in enumerate(st.session_state.messages):
        with st.chat_message(message["role"], avatar=":material/person:" if message["role"] == "user" else str(ASSETS / "mark.svg")):
            st.markdown(message["content"])
            if message.get("steps"):
                st.caption(" · ".join(message["steps"]))
            if message.get("unverified"):
                st.caption("Some details in this answer couldn't be matched to the jobs found. Check the posting before applying.")
        for job in message.get("jobs", []):
            job_card({"job": job}, f"a{number}")
    prompt = st.chat_input("Ask about jobs, skills, or your profile") or st.session_state.pop("pending_prompt", None)
    if not prompt:
        return
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.spinner("Thinking..."):
        response = request("POST", "/agent/chat", json={"message": prompt})
    if response is None:
        return
    if response.status_code >= 400:
        if response.status_code == 429:
            st.warning(
                "The assistant has reached its usage limit. Try again in a few minutes. Find jobs and For you still work.",
                icon=":material/hourglass_top:",
            )
        elif response.status_code in {502, 503}:
            st.error("The assistant couldn't answer right now. Please try again in a moment.")
        else:
            show_error(response)
        return
    body = response.json()
    steps = list(dict.fromkeys(TOOL_PHRASES.get(step["name"], "Looked something up") for step in body["tool_trace"] if step["success"]))
    retrieved = set(body["retrieved_job_ids"])
    jobs = []
    for job_id in dict.fromkeys(body["cited_job_ids"]):
        if job_id in retrieved:
            found = request("GET", f"/jobs/{job_id}", quiet=True)
            if found is not None and found.status_code == 200:
                jobs.append(found.json())
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": body["answer"],
            "steps": steps,
            "unverified": bool(body["grounding_warnings"]),
            "jobs": jobs,
        }
    )
    st.rerun()


def page_quality() -> None:
    page_header(
        "Search quality",
        "How often each search method puts the right jobs in its top 5, measured on a small fixed test set "
        "of sample postings and hand-labeled searches.",
    )
    if st.button("Run test", type="primary", icon=":material/play_arrow:"):
        with st.spinner("Running the test set..."):
            response = request("POST", "/evaluation/run")
        if response is None:
            return
        if response.status_code >= 400:
            show_error(response)
            return
        st.session_state.evaluation = response.json()
    body = st.session_state.get("evaluation")
    if not body:
        return
    st.space("small")
    for warning in body.get("label_warnings", []):
        st.warning(warning, icon=":material/rule:")
    labels = {
        "keyword": "Keyword",
        "semantic": "Meaning",
        "hybrid": "Meaning + profile",
        "hybrid_fixed_profile": "Meaning + other profile",
    }
    labels = {name: label for name, label in labels.items() if name in body}
    for column, name in zip(st.columns(len(labels)), labels):
        column.metric(labels[name], f"{body[name]['precision_at_5']:.2f}")
        column.caption(f"Precision@5 · Recall@5 {body[name]['recall_at_5']:.2f}")
    st.caption(
        f"{body['job_count']} sample postings, {body['query_count']} searches. "
        "“Meaning + other profile” ranks every search for the same Python/FastAPI candidate."
    )
    system = st.segmented_control("Per-search results", list(labels), format_func=labels.get, default="hybrid", required=True)
    rows = [
        {
            "Search": row["query"],
            "Precision@5": row["precision_at_5"],
            "Recall@5": row["recall_at_5"],
            "Expected jobs": ", ".join(map(str, row["relevant_ids"])) or "none",
            "Returned jobs": ", ".join(map(str, row["retrieved_ids"])),
        }
        for row in body[system]["queries"]
    ]
    st.dataframe(
        rows,
        width="stretch",
        hide_index=True,
        column_config={
            "Precision@5": st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.2f"),
            "Recall@5": st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.2f"),
        },
    )
    st.caption("The test postings are fictional and exist only for this measurement.")


def with_footer(page):
    def render() -> None:
        page()
        footer()

    render.__name__ = page.__name__
    return render


inject_styles()
st.logo(str(ASSETS / "logo.svg"), size="large")

SEARCH_PAGE = st.Page(with_footer(page_search), title="Find jobs", icon=":material/search:", default=True)
FOR_YOU_PAGE = st.Page(with_footer(page_for_you), title="For you", icon=":material/auto_awesome:", url_path="for-you")
PROFILE_PAGE = st.Page(with_footer(page_profile), title="Profile", icon=":material/person:", url_path="profile")
ASSISTANT_PAGE = st.Page(page_assistant, title="Assistant", icon=":material/forum:", url_path="assistant")
QUALITY_PAGE = st.Page(with_footer(page_quality), title="Search quality", icon=":material/insights:", url_path="quality")

navigation = st.navigation([SEARCH_PAGE, FOR_YOU_PAGE, PROFILE_PAGE, ASSISTANT_PAGE, QUALITY_PAGE], position="top")
health = request("GET", "/health", quiet=True)
if health is None or health.status_code != 200:
    st.warning("We can't reach Fitly right now. Some features may not work.", icon=":material/cloud_off:")
navigation.run()
