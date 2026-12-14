"""Shared TF-IDF corpus, cosine similarity and deterministic ranking."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from numbers import Real
from typing import Any, TYPE_CHECKING

from .dictionary import DEFAULT_SKILLS
from .config import DEFAULT_CONFIG, CONFIG_BY_NAME
from .preprocessing import EXPRESSION_PROFILE, canonical_skill_key, extract_skill_mentions, configured_vectorizer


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
    return _merge_fields(vacancy, ("description", "title", "requirements", "responsibilities"),
                         ("required_skills", "preferred_skills"))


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
    row_by_key: dict = field(default_factory=dict)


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


def fit_prepared(prepared, *, profile=EXPRESSION_PROFILE, config=None, base=None):
    corpus, shared_catalog, row_by_key, vacancy_index, candidate_indices = prepared
    # Historical profile arguments remain accepted for external callers. All
    # production calls now use the same v7 default unless a config is explicit.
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


def fit_corpus_tfidf(resumes, vacancy, corpus_resumes, corpus_vacancies, *,
                     profile=EXPRESSION_PROFILE, config=None):
    """Fit one shared TF-IDF representation, with an optional experimental configuration."""
    prepared = prepare_corpus(resumes, vacancy, corpus_resumes, corpus_vacancies)
    return fit_prepared(prepared, profile=profile, config=config)


def calculate_corpus_similarities(
    resumes: list[dict[str, Any]],
    vacancy: dict[str, Any],
    corpus_resumes: list[dict[str, Any]],
    corpus_vacancies: list[dict[str, Any]],
    *,
    profile: str = EXPRESSION_PROFILE,
    config=None,
) -> list[float | None]:
    """Fit once on the shared corpus, return cosine similarity on a 0..100 scale."""
    if not resumes:
        return []
    fitted = fit_corpus_tfidf(resumes, vacancy, corpus_resumes, corpus_vacancies, profile=profile, config=config)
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
    return [min(100.0, max(0.0, float(value) * 100)) if count else None
            for value, count in zip(values, candidates.getnnz(axis=1))]


def calculate_text_similarity(resume_text: str, vacancy_text: str) -> float | None:
    """Compatibility helper; callers should prefer corpus-fitted scoring."""
    if not resume_text.strip() or not vacancy_text.strip():
        return None
    return calculate_corpus_similarities([{"anonymized_text": resume_text}], {"description": vacancy_text}, [], [])[0]

RANKING_VERSION = "pure-tfidf-cosine-v7"
RESULT_FIELDS = (
    "resume_id",
    "candidate",
    "file_number",
    "file_type",
    "text_similarity",
    "score",
    "matched_skills",
    "missing_skills",
    "ranking_version",
)


def _bounded_score(value, name, *, nullable=False):
    if value is None and nullable:
        return None
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value) or not 0 <= value <= 100:
        raise ValueError(name + " must be a finite number between 0 and 100.")
    return float(value)


def build_candidate_metrics(resumes, similarities):
    """Preserve candidate alignment; coverage is computed by the graph."""
    if len(resumes) != len(similarities):
        raise ValueError("Candidate and TF-IDF counts differ.")
    rows, seen = [], set()
    for number, (resume, similarity) in enumerate(zip(resumes, similarities), 1):
        identifier = resume.get("resume_id")
        if not isinstance(identifier, str) or not identifier.strip() or identifier in seen:
            raise ValueError("Candidate IDs must be nonempty and unique.")
        seen.add(identifier)
        rows.append(
            {
                "resume_id": identifier,
                "candidate": "Кандидат " + identifier[-6:],
                "file_number": number,
                "file_type": resume.get("file_type", "pdf"),
                "text_similarity": _bounded_score(similarity, "TF-IDF", nullable=True),
            }
        )
    return rows


def ranking_key(row):
    """Missing lexical scores last, then descending cosine and stable ID."""
    identifier = row.get("resume_id")
    if not isinstance(identifier, str) or not identifier.strip():
        raise ValueError("A stable candidate ID is required.")
    lexical = _bounded_score(row.get("text_similarity"), "TF-IDF", nullable=True)
    return lexical is None, -(lexical or 0.0), identifier


def rank_result_rows(rows):
    results = []
    for row in rows:
        result = dict(row, score=row.get("text_similarity"), ranking_version=RANKING_VERSION)
        if result["score"] is None:
            result["status"] = "insufficient_text"
        else:
            result.pop("status", None)
        results.append(result)
    return sorted(results, key=ranking_key)


def public_result(row, *, default_version="legacy"):
    """Project historical records without changing their stored order or data."""
    fields = (
        WEIGHTED_RESULT_FIELDS
        if row.get("ranking_version", default_version) in WEIGHTED_RANKING_VERSIONS
        else RESULT_FIELDS
    )
    result = {key: value for key, value in row.items() if key in fields}
    result.setdefault("ranking_version", default_version)
    # Older v7 runs included this redundant field; the HTTP schema omits it.
    if result.get("status") == "scored":
        result.pop("status")
    return result

WEIGHTED_RANKING_VERSION = 'weighted-coverage-tfidf-v1'  # historical records only
LEMMATIZED_RANKING_VERSION = 'weighted-coverage-tfidf-lemma-v2'
PURE_RANKING_VERSION = 'pure-tfidf-cosine-v7'
WEIGHTED_RANKING_VERSIONS = (WEIGHTED_RANKING_VERSION, LEMMATIZED_RANKING_VERSION,
                            'pure-tfidf-cosine-v3', 'pure-tfidf-cosine-v6', PURE_RANKING_VERSION)
WEIGHTED_RESULT_FIELDS = ('resume_id', 'candidate', 'file_number', 'file_type',
                          'text_similarity', 'score', 'skill_coverage', 'matched_skills',
                          'missing_skills', 'matched_critical_skills', 'missing_critical_skills',
                          'ranking_version', 'status')


def pure_results(resumes, similarities, vacancy, *, _coverage_multiplier=1.0):
    required = {}
    for skill in vacancy.get('required_skills', []):
        required.setdefault(canonical_skill_key(skill), skill)
    critical = {canonical_skill_key(s) for s in vacancy.get('critical_skills', [])}
    # Legacy coverage is a diagnostic only; it never enters the cosine score.
    weights = {key: _coverage_multiplier if key in critical else 1.0 for key in required}
    total = sum(weights.values())
    rows = []
    for resume, metric in zip(resumes, build_candidate_metrics(resumes, similarities)):
        known = {canonical_skill_key(s) for s in resume.get('skills', [])}
        matched = [name for key, name in required.items() if key in known]
        score = metric['text_similarity']
        rows.append(dict(metric, score=score,
                         skill_coverage=100 * sum(weight for key, weight in weights.items() if key in known) / total if total else None,
                         matched_skills=matched,
                         missing_skills=[s for k, s in required.items() if k not in known],
                         matched_critical_skills=[s for k, s in required.items() if k in critical & known],
                         missing_critical_skills=[s for k, s in required.items() if k in critical - known],
                         ranking_version=PURE_RANKING_VERSION))
    return rank_result_rows(rows)


def weighted_results(resumes, similarities, vacancy, *, coverage_weight=0.0,
                     critical_multiplier=2.0, ranking_version=PURE_RANKING_VERSION):
    """Old API name and kwargs retained; all calls now return pure cosine."""
    if isinstance(critical_multiplier, bool) or not isinstance(critical_multiplier, Real) or not math.isfinite(critical_multiplier) or critical_multiplier <= 0:
        raise ValueError("critical_multiplier must be positive and finite.")
    return pure_results(resumes, similarities, vacancy, _coverage_multiplier=critical_multiplier)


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
    return {"score": len(matched) / len(required) * 100 if required else 0.0,
            "matched_skills": matched, "missing_skills": missing}


def calculate_score(resume_skills: list[str], vacancy_skills: list[str]) -> float:
    return float(analyze_skills(resume_skills, vacancy_skills)["score"])


