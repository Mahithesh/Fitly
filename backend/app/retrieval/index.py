"""Embedding index.

An embedding is a list of numbers that stands in for a piece of text.
Two texts with similar meaning get vectors that point in a similar direction.
Cosine similarity measures that angle. It does not read the words again.

FAISS stores those vectors and finds the nearest ones when its native library
is available. A NumPy exact-search fallback keeps small job sets working when
FAISS cannot load. With normalized vectors, inner product and cosine
similarity are the same number. Thirty-two jobs do not need an approximate index.
"""

from __future__ import annotations

import logging
import os
import threading
from typing import TYPE_CHECKING

import numpy as np

from app.config import DATA_DIR, get_settings

if TYPE_CHECKING:
    from app.models.job import Job

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

logger = logging.getLogger(__name__)

UNSPECIFIED = {"", "unspecified", "not specified"}


class EmbeddingModelUnavailable(RuntimeError):
    """Raised when the embedding model or one of its native dependencies cannot load."""


class _NumpyIndex:
    def __init__(self, vectors: np.ndarray) -> None:
        self.vectors = vectors
        self.ntotal = vectors.shape[0]

    def search(self, queries: np.ndarray, limit: int) -> tuple[np.ndarray, np.ndarray]:
        scores = queries @ self.vectors.T
        positions = np.argsort(-scores, axis=1, kind="stable")[:, :limit]
        return np.take_along_axis(scores, positions, axis=1), positions


def embedding_text(job: Job) -> str:
    """The text that represents a job in the vector index.

    MiniLM reads at most max_seq_length tokens (256) and drops the rest
    without an error. The title, skills, and short facts come first so they
    are always inside that window; the description fills what is left.
    The company is left out: names like "JobsForce India (recruiting for a
    confidential client)" say nothing about the work.
    """
    skills: list[str] = []
    for skill in job.required_skills + job.preferred_skills:
        if skill and skill.lower() not in {item.lower() for item in skills}:
            skills.append(skill)
    facts = [
        value
        for value in (job.category, job.experience_level and f"{job.experience_level} level", job.job_type)
        if value and value.lower().replace(" level", "") not in UNSPECIFIED
    ]
    lines = [f"{job.title}."]
    if skills:
        lines.append(f"Skills: {', '.join(skills)}.")
    if facts:
        lines.append(f"{', '.join(facts)}.")
    if job.location and job.location.lower() not in UNSPECIFIED:
        lines.append(f"Location: {job.location}.")
    lines.append(job.description)
    return " ".join(lines)


def token_count(text: str) -> int:
    """Tokens the embedding model sees, including its two special tokens."""
    tokenizer = get_embedding_model().tokenizer
    return len(tokenizer(text, add_special_tokens=True, truncation=False, verbose=False)["input_ids"])

_model = None
_model_lock = threading.Lock()


def get_embedding_model():
    """Load the sentence-transformer once per process.

    The first call downloads the model if it is not already cached.
    """
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                try:
                    from sentence_transformers import SentenceTransformer

                    name = get_settings().embedding_model_name
                    logger.info("Loading embedding model %s", name)
                    _model = SentenceTransformer(name)
                except ImportError as exc:
                    raise EmbeddingModelUnavailable(
                        "The embedding model or one of its dependencies could not be imported."
                    ) from exc
    return _model


class JobIndex:
    def __init__(self, persist: bool = True) -> None:
        self._index = None
        self._ids: list[int] = []
        self._stale = True
        self._lock = threading.Lock()
        self.persist = persist
        self.build_stats: dict[str, int] = {}
        self.faiss_path = DATA_DIR / "jobs.faiss"
        self.ids_path = DATA_DIR / "job_ids.npy"

    def mark_stale(self) -> None:
        with self._lock:
            self._stale = True

    def search(self, jobs: list[Job], query: str, limit: int) -> list[tuple[int, float]]:
        """Return (job_id, cosine similarity) pairs, highest similarity first."""
        if not jobs or limit < 1 or not query.strip():
            return []
        unique = list({job.id: job for job in jobs}.values())
        with self._lock:
            signature = sorted(job.id for job in unique)
            if self._stale or signature != self._ids or self._index is None:
                self._rebuild(unique)
            if self._index is None or self._index.ntotal == 0:
                return []
            if token_count(query) > get_embedding_model().max_seq_length:
                logger.info("Query is longer than the embedding window; only its start is embedded")
            vector = self._encode([query])
            k = min(limit, self._index.ntotal)
            scores, positions = self._index.search(vector, k)
            ids = list(self._ids)

        pairs: list[tuple[int, float]] = []
        for score, position in zip(scores[0], positions[0]):
            if int(position) < 0:
                continue
            pairs.append((ids[int(position)], float(score)))
        pairs.sort(key=lambda item: (-item[1], item[0]))
        return pairs

    def _rebuild(self, jobs: list[Job]) -> None:
        ordered = sorted(jobs, key=lambda job: job.id)
        if not ordered:
            self._index = None
            self._ids = []
            self._stale = False
            return
        texts = [embedding_text(job) for job in ordered]
        limit = get_embedding_model().max_seq_length
        lengths = [token_count(text) for text in texts]
        truncated = sum(1 for length in lengths if length > limit)
        self.build_stats = {
            "documents": len(texts),
            "token_limit": limit,
            "truncated": truncated,
            "longest": max(lengths),
        }
        if truncated:
            logger.info(
                "%d of %d job texts exceed %d tokens; their description tails are not embedded",
                truncated,
                len(texts),
                limit,
            )
        vectors = np.ascontiguousarray(self._encode(texts))
        try:
            import faiss
        except ImportError as exc:
            logger.warning("FAISS could not load; using exact NumPy search: %s", exc)
            index = _NumpyIndex(vectors)
        else:
            index = faiss.IndexFlatIP(vectors.shape[1])
            index.add(vectors)
        self._index = index
        self._ids = [job.id for job in ordered]
        self._stale = False
        if self.persist and not isinstance(index, _NumpyIndex):
            self._write_snapshot(index)

    def _encode(self, texts: list[str]) -> np.ndarray:
        model = get_embedding_model()
        vectors = model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
        return np.asarray(vectors, dtype="float32")

    def _write_snapshot(self, index) -> None:
        """Save the index so you can see it on disk.

        Search does not load this file back. The database is the source of
        truth, and 32 vectors are cheap to rebuild. Loading a file would risk
        serving vectors from jobs that have since been edited.
        """
        try:
            import faiss

            self.faiss_path.parent.mkdir(parents=True, exist_ok=True)
            faiss.write_index(index, str(self.faiss_path))
            np.save(self.ids_path, np.asarray(self._ids, dtype=np.int64))
        except Exception:
            logger.exception("Could not write the FAISS snapshot")
