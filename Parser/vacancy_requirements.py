"""Classify vacancy skill mentions using section context and explicit qualifiers."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from Parser.vacancy_context import starts_competency_statement
from Parser.vacancy_discovery import discover_skills
from Parser.vacancy_evidence import (
    candidate_confirmation_issue,
    catalog_skill_is_redundant,
    compound_constituent,
    scoped_skill_mentions,
    specific_candidate_name,
    specific_catalog_name,
)
from Parser.vacancy_phrases import normalize_skill_phrase
from scorer.lexical_skill_matching import coordinated_spans
from scorer.professional_expressions import COORDINATED_TESTS, ExpressionMention, _with_polarity
from scorer.skill_matching import canonical_skill_key, find_skill_mentions, skill_mentions

QUALIFIERS = {
    "not_required": re.compile(
        r"\b(?:не\s+(?:требу(?:ется|ются)|обязател(?:ен|ьн(?:о|а|ы))|"
        r"нуж(?:ен|на|но|ны)|явля(?:ется|ются)\s+обязательн(?:ым|ыми))|"
        r"необязател(?:ен|ьн(?:о|а|ы))|(?:без|нет)\s+(?:опыта|знаний|навыков)|"
        r"not\s+(?:required|mandatory|necessary)|"
        r"(?:no|without)\s+(?:experience|knowledge|skills)(?:\s+required)?|"
        r"обучим|научим|обучаем\s+с\s+нуля|we\s+(?:will\s+)?teach)\b", re.I,
    ),
    "preferred": re.compile(
        r"\b(?:буд(?:ет|ут)\s+(?:(?:большим|дополнительным)\s+)?(?:плюсом|преимуществом)|"
        r"(?:(?:большим|дополнительным)\s+)?(?:плюсом|преимуществом)\s+буд(?:ет|ут)|"
        r"(?:большой|дополнительный)\s+плюс|(?:явля(?:ется|ются)\s+)?преимуществом|желател(?:ен|ьн(?:о|а|ы|ый|ая|ые))|"
        r"приветству(?:ется|ются)|nice[\s-]+to[\s-]+have|preferred|optional)\b|"
        r"(?<=[—–-])\s*(?:плюс|преимущество)\b", re.I,
    ),
    "required": re.compile(
        r"\b(?:обязател(?:ен|ьн(?:о|а|ы|ый|ая|ые))|требу(?:ется|ются)|"
        r"необходим(?:о|а|ы)?|must[\s-]+have|required|mandatory|essential)\b", re.I,
    ),
}
# A period within .NET, Node.js or a version number is not a sentence boundary.
CLAUSE_BREAK = re.compile(r"[;!?]|\.(?=\s|$)|\s+(?:а(?!\s+также\b)|но|but|however)\s+", re.I)
LIST_BREAK = re.compile(r",|\s+(?:и|а\s+также|and|as\s+well\s+as)\s+", re.I)


@dataclass
class SkillClassification:
    required_skills: list[str] = field(default_factory=list)
    preferred_skills: list[str] = field(default_factory=list)
    evidence: list[dict[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    context_candidates: list[dict[str, str]] = field(default_factory=list)
    unconfirmed_candidates: list[dict[str, str]] = field(default_factory=list)


def _qualifier(text: str, catalog: list[str], backend: str = "regex", discover=False, include_phrases=False,
               model_mentions: tuple[ExpressionMention, ...] = ()) -> tuple[str, bool] | None:
    """Return status and whether its marker follows a skill in this list item."""
    markers = []
    negative_spans = [match.span() for match in QUALIFIERS["not_required"].finditer(text)]
    for status, pattern in QUALIFIERS.items():
        for match in pattern.finditer(text):
            # 'required' within 'not required' is part of one negative marker.
            if status != "not_required" and any(start <= match.start() < end for start, end in negative_spans):
                continue
            markers.append((status, match.start()))
    if not markers:
        return None
    if len({status for status, _ in markers}) > 1:
        return "ambiguous", False
    status, start = min(markers, key=lambda marker: marker[1])
    return status, bool(any(mention.end <= start for mention in model_mentions)
                        or find_skill_mentions(text[:start], catalog, backend=backend)
                        or discover and discover_skills(text[:start], catalog, backend=backend, include_phrases=include_phrases))


def _classify_clause(text: str, default: str, catalog: list[str], backend: str = "regex", discover=False,
                     include_phrases=False, model_mentions: tuple[ExpressionMention, ...] = ()):
    """Resolve list qualifiers within one clause; never carry them to another."""
    classified = []
    inherited = None
    protected = [match.span() for match in COORDINATED_TESTS.finditer(text)]
    mentions = skill_mentions(text, catalog, backend=backend)
    shared_action_starts = {m.start for m in mentions if m.text.isalpha() and " " in m.canonical}
    protected.extend(coordinated_spans(text, shared_action_starts=shared_action_starts))
    protected.extend((m.start, m.end) for m in mentions)
    protected.extend((m.start, m.end) for m in model_mentions)
    local_groups = []
    for group in re.finditer(r"\(([^()]*)\)", text):
        if not any(pattern.search(group[1]) for pattern in QUALIFIERS.values()):
            continue
        left, right = group.span(1)
        if any(left <= m.start < m.end <= right for m in (*mentions, *model_mentions)) or (
            discover and discover_skills(group[1], catalog, backend=backend, context=text, include_phrases=include_phrases)
        ):
            local_groups.append((left, right))
    protected.extend(local_groups)
    breaks = [(m.start(), m.end()) for m in LIST_BREAK.finditer(text)
              if not any(left <= m.start() < right for left, right in protected)]
    for left, right in local_groups:
        breaks.extend(((left - 1, left), (right, right + 1)))
    breaks.sort()
    starts = [0, *(end for _, end in breaks)]
    ends = [*(start for start, _ in breaks), len(text)]
    for left, right in zip(starts, ends):
        raw = text[left:right]
        trim = " \t,•"
        item = raw.strip(trim)
        if not item:
            continue
        start = left + len(raw) - len(raw.lstrip(trim))
        end = start + len(item)
        spans = tuple(replace(m, start=m.start-start, end=m.end-start)
                      for m in model_mentions if start <= m.start < m.end <= end)
        marker = _qualifier(item, catalog, backend, discover, include_phrases, spans)
        if marker:
            status, follows_skill = marker
            local_marker = any(left <= start < end <= right for left, right in local_groups) or any(
                _qualifier(group, catalog, backend, discover, include_phrases) for group in re.findall(r"\(([^()]*)\)", item)
            )
            if follows_skill and inherited is None and not local_marker and not starts_competency_statement(item):
                # 'Python, SQL are preferred': apply the trailing qualifier to
                # preceding items that do not yet have an explicit qualifier.
                classified = [(previous, status, "list_marker", previous_spans)
                              for previous, _, _, previous_spans in classified]
            if not local_marker:
                inherited = status
            rule = "explicit_marker"
        else:
            status = inherited or default
            rule = "list_marker" if inherited else "section_default"
        classified.append((item, status, rule, spans))
    return classified


def classify_vacancy_skills(
    requirements: list[str], preferred: list[str], catalog: list[str], *, backend: str = "regex",
    other_sections: dict[str, list[str]] | None = None,
    discover_unknown: bool = False,
    discover_phrases: bool = False,
    model_mentions: dict[str, list[ExpressionMention]] | None = None,
    ner_only: bool = False,
) -> SkillClassification:
    """Classify known positive mentions; preserve evidence for review.

    Mandatory mentions take priority over preferences. Contradictory mandatory
    and 'not required' mentions are excluded from both lists and flagged.
    Existing explicit denials such as 'без опыта Docker' remain excluded by
    the shared skill matcher.
    """
    result = SkillClassification()
    statuses: dict[str, set[str]] = {}
    discovered = {}
    catalog_names = {canonical_skill_key(name) for name in catalog if isinstance(name, str)}
    sections = [("requirements", requirements, "required"), ("preferred", preferred, "preferred")]
    sections.extend((name, lines, name) for name, lines in (other_sections or {}).items()
                    if name not in {"requirements", "preferred"})
    for section, lines, default in sections:
        for line in lines:
            found = skill_mentions(line, catalog, backend=backend)
            learned = [
                mention for mention in (model_mentions or {}).get(line, ())
                if ner_only or not any(m.start < mention.end and mention.start < m.end for m in found)
            ] if section != "conditions" else []
            spans = [(m.start, m.end) for m in [*found, *learned]]
            breaks = [m for m in CLAUSE_BREAK.finditer(line)
                      if not any(left <= m.start() < right for left, right in spans)]
            starts = [0, *(m.end() for m in breaks)]
            ends = [*(m.start() for m in breaks), len(line)]
            for left, right in zip(starts, ends):
                clause = line[left:right]
                local = [replace(m, start=m.start-left, end=m.end-left)
                         for m in learned if left <= m.start < m.end <= right]
                local = _with_polarity(clause, local) if local else []
                for text, status, rule, inferred in _classify_clause(
                    clause, default, catalog, backend, discover_unknown, discover_phrases, tuple(local),
                ):
                    # Explicit markers outside requirement sections remain contextual.
                    if default not in {"required", "preferred"} and status != "not_required":
                        status, rule = default, "section_context"
                    positive_requirement = status in {"required", "preferred"}
                    known = [] if ner_only else skill_mentions(text, catalog, backend=backend)
                    scoped = scoped_skill_mentions(text, clause, catalog_names) if not ner_only and positive_requirement else []
                    names_and_sources = {}
                    for mention in [*known, *scoped]:
                        if mention.negated and mention.negation_kind != "requirement":
                            continue
                        if any(s.canonical != mention.canonical and s.start <= mention.start < mention.end <= s.end
                               for s in scoped):
                            continue
                        if positive_requirement and catalog_skill_is_redundant(mention, text, known):
                            continue
                        name = specific_catalog_name(mention, text, clause, catalog_names)
                        names_and_sources[name] = "catalog"
                        constituent = compound_constituent(mention, catalog_names)
                        if constituent:
                            names_and_sources[constituent] = "catalog"
                    new_mentions = discover_skills(text, catalog, backend=backend, context=clause, include_phrases=discover_phrases) if not ner_only and discover_unknown and section in {"requirements", "preferred"} else []
                    accepted_new_mentions = []
                    for mention in new_mentions:
                        if any(s.start < mention.end and mention.start < s.end for s in scoped):
                            continue
                        source = "unregistered_phrase" if mention.kind == "candidate_phrase" else "unregistered_identifier"
                        issue = candidate_confirmation_issue(mention, text, clause) if positive_requirement else None
                        if issue:
                            result.unconfirmed_candidates.append({
                                "text": mention.text, "context": clause.strip(), "section": section,
                                "source": source, "reason": issue,
                            })
                            continue
                        accepted_new_mentions.append(mention)
                        name = specific_candidate_name(mention, text, clause, catalog_names) or mention.name
                        discovered.setdefault(canonical_skill_key(name), name)
                        names_and_sources.setdefault(name, source)
                    known_keys = {canonical_skill_key(value) for value in names_and_sources}
                    for mention in inferred:
                        if mention.negated and mention.negation_kind != "requirement" and status != "not_required":
                            continue
                        if any(m.start < mention.end and mention.start < m.end for m in [*accepted_new_mentions, *scoped]):
                            continue
                        exact = skill_mentions(mention.name, catalog, backend=backend)
                        name = next((m.name for m in exact if m.start == 0 and m.end == len(mention.name)), None)
                        if name is None and section not in {"requirements", "preferred"}:
                            result.context_candidates.append({"text": mention.text, "section": section})
                            continue
                        issue = candidate_confirmation_issue(mention, text, clause) if name is None and positive_requirement else None
                        if issue:
                            result.unconfirmed_candidates.append({
                                "text": mention.text, "context": clause.strip(), "section": section,
                                "source": "spacy_ner", "reason": issue,
                            })
                            continue
                        name = name or specific_candidate_name(mention, text, clause, catalog_names) or normalize_skill_phrase(mention.name)
                        key = canonical_skill_key(name)
                        if key not in known_keys:
                            discovered.setdefault(key, name)
                            names_and_sources[name] = "spacy_ner"
                            known_keys.add(key)
                    for skill, source in names_and_sources.items():
                        key = canonical_skill_key(skill)
                        if section in {"requirements", "preferred"}:
                            statuses.setdefault(key, set()).add(status)
                        result.evidence.append({
                            "skill": skill, "status": status, "section": section,
                            "text": text, "context": clause.strip(), "rule": rule,
                            "source": source,
                        })
    # Keep the catalog order and canonical deduplication used by the old parser.
    seen = set()
    for skill in [*catalog, *discovered.values()]:
        key = canonical_skill_key(skill)
        if key in seen:
            continue
        seen.add(key)
        mentions = statuses.get(key, set())
        if "ambiguous" in mentions or {"required", "not_required"} <= mentions:
            result.warnings.append("conflicting_skill_requirements:" + skill)
        elif "required" in mentions:
            result.required_skills.append(skill)
        elif "preferred" in mentions:
            result.preferred_skills.append(skill)
    return result
