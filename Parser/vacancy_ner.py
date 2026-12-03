"""Load a trained spaCy skill recognizer and return source spans."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from threading import Lock

from Parser.vacancy_input import VacancyParseError
from scorer.lexical_skill_matching import parsed_word
from scorer.professional_expressions import ExpressionMention, canonical_skill_key

SKILL_LABEL = "SKILL"
BEAM_SCORE_CUTOFF = 0.85
_MODEL_LOAD_LOCK = Lock()
_RUSSIAN_WORD = re.compile(r"[а-яё]+", re.I)
_INCOMPLETE_BOUNDARY = {"PREP", "CONJ", "PRCL"}
_GENERAL_HEADS = {
    "коммерческий",
    "практический",
    "уверенный",
    "глубокий",
    "основной",
    "принцип",
    "задача",
    "изучение",
    "настройка",
    "подбор",
    "работа",
    "функция",
    "порядок",
    "средство",
    "опыт",
    "знание",
    "умение",
    "область",
    "требование",
    "отличный",
    "желание",
}
_GENERAL_STANDALONE = {
    "разработка",
    "обеспечение",
    "решение",
    "поддержка",
    "знания",
    "development",
    "programming",
    "practice",
    "language",
    "languages",
    "pattern",
}
_VAGUE_ENDINGS = {
    "средств",
    "систем",
    "технологий",
    "решений",
    "формирования",
    "инструментов",
    "процессов",
    "принципы",
}
_GENERIC_ENGLISH = re.compile(r"^(?:programming languages?|framework(?:\s+v?\d[\w.]*)?)$", re.I)
_JOB_NOUNS = {"инженер", "программист", "разработчик", "менеджер", "специалист"}


@dataclass(frozen=True)
class ScoredSkillSpan:
    mention: ExpressionMention
    score: float


class VacancySkillModel:
    def __init__(self, pipeline, revision: str):
        self.pipeline = pipeline
        self.revision = revision
        self._lock = Lock()

    def find_many(self, lines: list[str]) -> dict[str, list[ExpressionMention]]:
        return {line: [candidate.mention for candidate in candidates if valid_candidate(line, candidate.mention)]
                for line, candidates in self.raw_candidates(lines, minimum_score=BEAM_SCORE_CUTOFF).items()}

    def raw_candidates(self, lines: list[str], *, minimum_score: float = 0.0) -> dict[str, list[ScoredSkillSpan]]:
        """Return NER spans and their beam scores before applying boundary rules."""
        unique = list(dict.fromkeys(lines))
        found = {}
        ner = self.pipeline.get_pipe("ner")
        with self._lock:
            for offset in range(0, len(unique), 32):
                docs = list(self.pipeline.pipe(unique[offset : offset + 32], disable=["ner"]))
                beams = ner.beam_parse(docs, beam_width=16, beam_density=0.0001)
                for doc, scores in zip(docs, ner.scored_ents(beams), strict=True):
                    mentions = []
                    for (start, end, label), score in sorted(scores.items()):
                        if label != SKILL_LABEL or score < minimum_score:
                            continue
                        span = doc[start:end]
                        mentions.append(
                            ScoredSkillSpan(ExpressionMention(
                                canonical_skill_key(span.text), " ".join(span.text.split()), "ner_skill",
                                span.text, span.start_char, span.end_char,
                            ), score)
                        )
                    found[doc.text] = mentions
        return found


def valid_candidate(text: str, mention: ExpressionMention) -> bool:
    return _valid_surface(mention.text) and not _partial_technical_name(text, mention.start, mention.end)


def _valid_surface(text: str) -> bool:
    if not (
        1 <= len(text) <= 100
        and len(text.split()) <= 8
        and any(ch.isalpha() for ch in text)
        and not re.search(r"[,;:!?\r\n•]|(?:https?://|@)", text)
        and text[0] not in "-—–,)"
        and text[-1] not in ".,:(/-—–"
    ):
        return False
    if len(text) == 1 and text.casefold() not in {"c", "r", "с"}:
        return False
    if _GENERIC_ENGLISH.fullmatch(text):
        return False
    words = text.casefold().split()
    first = parsed_word(words[0]) if _RUSSIAN_WORD.fullmatch(words[0]) else None
    last = parsed_word(words[-1]) if _RUSSIAN_WORD.fullmatch(words[-1]) else None
    if first and (first.normal_form in _GENERAL_HEADS or first.tag.POS in _INCOMPLETE_BOUNDARY | {"INFN", "VERB"}):
        return False
    if last and last.tag.POS in _INCOMPLETE_BOUNDARY | {"ADJF"}:
        return False
    if last and last.normal_form in _JOB_NOUNS:
        return False
    if len(words) == 1:
        if words[0] in _GENERAL_STANDALONE:
            return False
        if first and not text.isupper():
            return first.tag.POS == "NOUN" and first.normal_form.endswith(("ость", "ция", "ирование", "истика"))
    return len(words) != 2 or words[-1] not in _VAGUE_ENDINGS


def _partial_technical_name(text: str, start: int, end: int) -> bool:
    if not text[start:end].isascii():
        return False
    return (
        start >= 2
        and text[start - 1] in ".-+#"
        and text[start - 2].isalnum()
        or end + 1 < len(text)
        and text[end] in ".-+#"
        and text[end + 1].isalnum()
    )


def load_vacancy_skill_model(path: str | Path) -> VacancySkillModel:
    """Load once per location. Use a new directory or restart after replacing weights."""
    with _MODEL_LOAD_LOCK:
        return _load(Path(path).expanduser().resolve())


@lru_cache(maxsize=4)
def _load(directory: Path) -> VacancySkillModel:
    if not directory.is_dir() or not (directory / "config.cfg").is_file():
        raise VacancyParseError("Укажите каталог обученной модели spaCy с файлом config.cfg.")
    try:
        import spacy
    except ImportError as exc:
        raise VacancyParseError("Для обученной модели установите requirements-skills.txt.") from exc
    try:
        pipeline = spacy.load(directory)
        model = pipeline.get_pipe("ner")
        if SKILL_LABEL not in model.labels:
            raise ValueError(f"Модель должна распознавать метку {SKILL_LABEL}.")
        digest = hashlib.sha256()
        for item in sorted(file for file in directory.rglob("*") if file.is_file()):
            digest.update(item.relative_to(directory).as_posix().encode() + b"\0")
            digest.update(hashlib.sha256(item.read_bytes()).digest())
    except (OSError, ValueError, KeyError) as exc:
        raise VacancyParseError(f"Не удалось загрузить модель навыков spaCy. {exc}") from exc
    return VacancySkillModel(pipeline, digest.hexdigest())
