import sys
from types import SimpleNamespace

import numpy as np
import pytest

from app.retrieval.index import JobIndex, embedding_text, get_embedding_model, token_count
from tests.factories import make_job


@pytest.fixture(scope="module")
def model():
    return get_embedding_model()


def test_embeddings_have_384_dimensions_and_unit_length(model):
    vectors = JobIndex(persist=False)._encode(["Python backend developer", "Data analyst with Tableau"])
    assert vectors.shape == (2, 384)
    assert vectors.dtype == np.float32
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-5)


def test_index_scores_are_cosine_similarity(model):
    jobs = [make_job(10, "Data Analyst", ["SQL", "Tableau"]), make_job(20, "Backend Developer", ["Python"])]
    index = JobIndex(persist=False)
    pairs = dict(index.search(jobs, "SQL dashboards", 2))
    encoder = JobIndex(persist=False)._encode
    query = encoder(["SQL dashboards"])[0]
    for job in jobs:
        expected = float(np.dot(query, encoder([embedding_text(job)])[0]))
        assert pairs[job.id] == pytest.approx(expected, abs=1e-5)


def test_index_positions_map_back_to_job_ids(model):
    jobs = [
        make_job(42, "Data Analyst", ["SQL", "Tableau"], description="Build Tableau dashboards from SQL."),
        make_job(7, "Machine Learning Engineer, Computer Vision", ["PyTorch", "OpenCV"],
                 description="Train object detection models."),
        make_job(19, "Backend Developer", ["Python", "FastAPI"], description="Build REST APIs in FastAPI."),
    ]
    index = JobIndex(persist=False)
    assert index.search(jobs, "object detection with PyTorch", 1)[0][0] == 7
    assert index.search(jobs, "Tableau dashboards", 1)[0][0] == 42
    assert index._ids == [7, 19, 42]


def test_numpy_search_fallback_when_faiss_is_unavailable(monkeypatch):
    monkeypatch.setitem(sys.modules, "faiss", None)
    monkeypatch.setattr("app.retrieval.index.get_embedding_model", lambda: SimpleNamespace(max_seq_length=256))
    monkeypatch.setattr("app.retrieval.index.token_count", lambda text: 1)

    def encode(_index, texts):
        return np.asarray(
            [[0, 1] if "object detection" in text.lower() else [1, 0] for text in texts],
            dtype=np.float32,
        )

    monkeypatch.setattr(JobIndex, "_encode", encode)
    jobs = [
        make_job(42, "Data Analyst", ["SQL", "Tableau"], description="Build Tableau dashboards from SQL."),
        make_job(7, "Machine Learning Engineer", ["PyTorch"], description="Train object detection models."),
    ]

    index = JobIndex(persist=False)
    hits = index.search(jobs, "object detection with PyTorch", 1)

    assert hits[0][0] == 7
    assert index._index.ntotal == 2


def test_index_rebuilds_when_jobs_change_and_is_deterministic(model):
    first = [make_job(1, "Data Analyst", ["SQL"]), make_job(2, "Backend Developer", ["Python"])]
    index = JobIndex(persist=False)
    before = index.search(first, "analyst", 2)
    assert index.search(list(reversed(first)), "analyst", 2) == before
    added = first + [make_job(3, "Senior Data Analyst", ["SQL", "Excel"])]
    assert {job_id for job_id, _ in index.search(added, "analyst", 3)} == {1, 2, 3}
    index.mark_stale()
    again = index.search(first, "analyst", 2)
    assert [job_id for job_id, _ in again] == [job_id for job_id, _ in before]
    assert [score for _, score in again] == pytest.approx([score for _, score in before], abs=1e-6)


def test_skills_stay_inside_the_window_for_long_descriptions(model):
    filler = "We value teamwork and clear communication with stakeholders. " * 80
    job = make_job(1, "Backend Developer", ["Python", "FastAPI", "PostgreSQL"], description=filler)
    text = embedding_text(job)
    assert token_count(text) > model.max_seq_length
    assert token_count(text[: text.index("PostgreSQL") + len("PostgreSQL")]) < model.max_seq_length

    index = JobIndex(persist=False)
    index.search([job, make_job(2, "Data Analyst", ["Excel"])], "FastAPI PostgreSQL developer", 2)
    assert index.build_stats["truncated"] == 1
    assert index.search([job, make_job(2, "Data Analyst", ["Excel"])], "FastAPI PostgreSQL developer", 1)[0][0] == 1


def test_embedding_text_skips_company_and_unspecified_fields():
    job = make_job(1, "Data Scientist", ["Python", "python", "SQL"], company="Confidential Client",
                   experience_level="unspecified", job_type="unspecified")
    text = embedding_text(job)
    assert text.startswith("Data Scientist. Skills: Python, SQL.")
    assert "Confidential" not in text
    assert "unspecified" not in text


def test_long_query_still_returns_results(model):
    query = " ".join(["python backend developer with fastapi and postgresql"] * 60)
    assert token_count(query) > model.max_seq_length
    hits = JobIndex(persist=False).search([make_job(1, "Backend Developer", ["Python"])], query, 1)
    assert hits and hits[0][0] == 1


def test_empty_query_and_empty_job_list_return_nothing(model):
    index = JobIndex(persist=False)
    assert index.search([make_job(1, "Backend Developer", ["Python"])], "   ", 5) == []
    assert index.search([], "python", 5) == []
    assert index.search([make_job(1, "Backend Developer", ["Python"])], "python", 0) == []


def test_duplicate_documents_are_indexed_once(model):
    job = make_job(5, "Backend Developer", ["Python"])
    twin = make_job(6, "Backend Developer", ["Python"])
    index = JobIndex(persist=False)
    hits = index.search([job, job, twin], "python backend", 5)
    assert [job_id for job_id, _ in hits] == [5, 6]
    assert hits[0][1] == pytest.approx(hits[1][1], abs=1e-6)
    assert index._index.ntotal == 2
