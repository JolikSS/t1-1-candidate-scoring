"""Shared TF-IDF corpus, cosine similarity and deterministic ranking."""

from __future__ import annotations

import re
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from typing import TYPE_CHECKING, Any

from .config import CONFIG_BY_NAME, DEFAULT_CONFIG, MINIMAL_PROFILE
from .dictionary import DEFAULT_SKILLS
from .preprocessing import LEMMA_PROFILE, canonical_skill_key, configured_vectorizer, extract_skill_mentions
from .ranking import PURE_RANKING_VERSION
from .weighted_ranking import (
    LEMMATIZED_RANKING_VERSION,
    MINIMAL_WEIGHTED_RANKING_VERSION,
    WEIGHTED_RANKING_VERSION,
    coverage_rows,
    weighted_results,
)

if TYPE_CHECKING:
    from sklearn.feature_extraction.text import TfidfVectorizer


def __getattr__(name):
    # Preserve the old public import without loading sklearn for Parser-only calls.
    if name == "TfidfVectorizer":
        from sklearn.feature_extraction.text import TfidfVectorizer

        return TfidfVectorizer
    raise AttributeError(name)


def _normalized(value: str) -> str:
    return " ".join(value.casefold().replace("ё", "е").split())


def _contains(text: str, part: str) -> bool:
    part = _normalized(part)
    return bool(part) and bool(re.search(r"(?<![\w.])" + re.escape(part) + r"(?![\w+#]|\.(?=\w))", _normalized(text)))


def _merge_fields(item: dict, fields: tuple[str, ...], skill_fields: tuple[str, ...]) -> str:
    """Keep source text once; append only independent fields and missing skill names."""
    chunks = []
    for field in fields:
        value = str(item.get(field) or "").strip()
        if not value:
            continue
        previous = "\n".join(chunks)
        if _contains(previous, value):
            continue
        # Compare against previous fields, not against repeated source occurrences.
        lines = [line for line in value.splitlines() if not _contains(previous, line)]
        if lines:
            chunks.append("\n".join(lines))
    text = "\n\n".join(chunks)
    skills = {}
    for field in skill_fields:
        for name in item.get(field) or ():
            if isinstance(name, str) and name.strip():
                skills.setdefault(canonical_skill_key(name), name.strip())
    if skills and text:
        # Include negative mentions here too: a structured list must not turn a
        # negative statement in the source into a positive skill feature.
        mentions = extract_skill_mentions(text, tuple(skills.values()))
        for mention in mentions:
            skills.pop(mention.canonical, None)
    return "\n\n".join(part for part in (text, ", ".join(skills.values())) if part)


def _weighted_vacancy(vacancy: dict[str, Any]) -> str:
    return _merge_fields(
        vacancy, ("description", "title", "requirements", "responsibilities"), ("required_skills", "preferred_skills")
    )


def _weighted_resume(resume: dict[str, Any]) -> str:
    return _merge_fields(resume, ("anonymized_text", "title", "experience", "education"), ("skills",))


@dataclass
class CorpusTfidf:
    vectorizer: TfidfVectorizer
    matrix: Any
    vacancy_index: int
    candidate_indices: list[int]
    documents: list[str]
    catalog: tuple[str, ...]
    row_by_key: dict = dataclass_field(default_factory=dict)


def prepare_corpus(resumes, vacancy, corpus_resumes, corpus_vacancies):
    """Prepare unique documents and the shared professional catalog."""
    documents_by_key = {}
    prepared = {}

    def register(kind, item):
        cache_key = kind, id(item)
        if cache_key not in prepared:
            prepared[cache_key] = (_weighted_resume if kind == "resume" else _weighted_vacancy)(item)
        document = prepared[cache_key]
        key = kind, item.get("resume_id" if kind == "resume" else "id") or document
        if key in documents_by_key and documents_by_key[key] != document:
            raise ValueError("One document ID refers to different comparison texts.")
        documents_by_key.setdefault(key, document)
        return key

    for item in corpus_vacancies:
        register("vacancy", item)
    for item in corpus_resumes:
        register("resume", item)
    compared_keys = [register("vacancy", vacancy)] + [register("resume", item) for item in resumes]
    corpus = list(documents_by_key.values())
    row_by_key = {key: row for row, key in enumerate(documents_by_key)}
    catalog = {}
    for skill in DEFAULT_SKILLS:
        catalog.setdefault(canonical_skill_key(skill), skill)
    for item in [*corpus_resumes, *corpus_vacancies, *resumes, vacancy]:
        for field in ("skills", "required_skills", "preferred_skills"):
            for skill in item.get(field, []) or []:
                if isinstance(skill, str) and skill.strip():
                    catalog.setdefault(canonical_skill_key(skill), skill.strip())
    shared_catalog = tuple(catalog.values())
    vacancy_index = row_by_key[compared_keys[0]]
    candidate_indices = [row_by_key[key] for key in compared_keys[1:]]
    return corpus, shared_catalog, row_by_key, vacancy_index, candidate_indices


def fit_prepared(prepared, *, config=None, base=None):
    corpus, shared_catalog, row_by_key, vacancy_index, candidate_indices = prepared
    if config is None:
        config = DEFAULT_CONFIG
    if isinstance(config, str):
        config = CONFIG_BY_NAME[config]
    vectorizer = configured_vectorizer(config, shared_catalog, base=base)
    try:
        matrix = vectorizer.fit_transform(corpus)
    except ValueError as exc:
        if any(reason in str(exc).casefold() for reason in ("empty vocabulary", "after pruning", "max_df corresponds")):
            matrix = None
        else:
            raise
    return CorpusTfidf(vectorizer, matrix, vacancy_index, candidate_indices, corpus, shared_catalog, row_by_key)


def fit_corpus_tfidf(resumes, vacancy, corpus_resumes, corpus_vacancies, *, config=None):
    """Fit one shared TF-IDF representation, with an optional experimental configuration."""
    prepared = prepare_corpus(resumes, vacancy, corpus_resumes, corpus_vacancies)
    return fit_prepared(prepared, config=config)


def calculate_corpus_similarities(
    resumes: list[dict[str, Any]],
    vacancy: dict[str, Any],
    corpus_resumes: list[dict[str, Any]],
    corpus_vacancies: list[dict[str, Any]],
    *,
    config=None,
) -> list[float | None]:
    """Fit once on the shared corpus, return cosine similarity on a 0..100 scale."""
    if not resumes:
        return []
    fitted = fit_corpus_tfidf(resumes, vacancy, corpus_resumes, corpus_vacancies, config=config)
    return score_fitted(fitted, fitted.vacancy_index, fitted.candidate_indices)


def score_fitted(fitted: CorpusTfidf, vacancy_index: int, candidate_indices: list[int]) -> list[float | None]:
    """Reuse a fitted corpus for another query without refitting IDF."""
    if not candidate_indices:
        return []
    if fitted.matrix is None or fitted.matrix[vacancy_index].nnz == 0:
        raise ValueError("Vacancy has no TF-IDF features.")
    candidates = fitted.matrix[candidate_indices]
    # L2-normalized TF-IDF: the dot product equals cosine similarity.
    values = (candidates @ fitted.matrix[vacancy_index].T).toarray().ravel()
    return [
        min(100.0, max(0.0, float(value) * 100)) if count else None
        for value, count in zip(values, candidates.getnnz(axis=1))
    ]


def calculate_text_similarity(resume_text: str, vacancy_text: str) -> float | None:
    """Compatibility helper; callers should prefer corpus-fitted scoring."""
    if not resume_text.strip() or not vacancy_text.strip():
        return None
    return calculate_corpus_similarities([{"anonymized_text": resume_text}], {"description": vacancy_text}, [], [])[0]


def score_candidates(
    candidates, vacancy, corpus_resumes, corpus_vacancies, *, profile, coverage_weight, critical_multiplier
):
    """Run the selected feature profile and return its ranking version and rows."""
    similarities = calculate_profile_similarities(
        candidates, vacancy, corpus_resumes, corpus_vacancies, profile=profile
    )
    return rank_similarities(
        candidates,
        similarities,
        vacancy,
        profile=profile,
        coverage_weight=coverage_weight,
        critical_multiplier=critical_multiplier,
    )


def calculate_profile_similarities(candidates, vacancy, corpus_resumes, corpus_vacancies, *, profile):
    if profile == MINIMAL_PROFILE:
        return calculate_corpus_similarities(candidates, vacancy, corpus_resumes, corpus_vacancies)
    from .text_similarity import calculate_corpus_similarities as legacy_similarities

    return legacy_similarities(candidates, vacancy, corpus_resumes, corpus_vacancies, profile=profile)


def rank_similarities(candidates, similarities, vacancy, *, profile, coverage_weight, critical_multiplier):
    if profile == MINIMAL_PROFILE:
        if coverage_weight == 0:
            rows = coverage_rows(candidates, similarities, vacancy, critical_multiplier=critical_multiplier)
            for row in rows:
                row["score"] = row["text_similarity"]
                row["ranking_version"] = PURE_RANKING_VERSION
                if row["score"] is None:
                    row["status"] = "insufficient_text"
            rows.sort(key=lambda row: (row["score"] is None, -(row["score"] or 0.0), row["resume_id"]))
            return PURE_RANKING_VERSION, rows
        version = MINIMAL_WEIGHTED_RANKING_VERSION
    else:
        version = LEMMATIZED_RANKING_VERSION if profile == LEMMA_PROFILE else WEIGHTED_RANKING_VERSION
    return version, weighted_results(
        candidates,
        similarities,
        vacancy,
        coverage_weight=coverage_weight,
        critical_multiplier=critical_multiplier,
        ranking_version=version,
    )


# Historical skill-coverage helpers: diagnostics only, not the ranking score.
def _normalize_skills(skills: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for skill in skills:
        if isinstance(skill, str) and skill.strip():
            display = skill.strip()
            result.setdefault(canonical_skill_key(display), display)
    return result


def analyze_skills(resume_skills: list[str], vacancy_skills: list[str]) -> dict[str, object]:
    required = _normalize_skills(vacancy_skills)
    candidate = _normalize_skills(resume_skills)
    matched = [display for key, display in required.items() if key in candidate]
    missing = [display for key, display in required.items() if key not in candidate]
    return {
        "score": len(matched) / len(required) * 100 if required else 0.0,
        "matched_skills": matched,
        "missing_skills": missing,
    }


def calculate_score(resume_skills: list[str], vacancy_skills: list[str]) -> float:
    return float(analyze_skills(resume_skills, vacancy_skills)["score"])
