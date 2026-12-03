"""Check whether a proposed match describes a candidate skill."""

import re

from Parser.vacancy_context import infer_statement
from scorer.professional_expressions import ExpressionMention, _with_polarity, canonical_skill_key

_ORGANIZATION = re.compile(r"\b(?:бизнес\w*|работодател\w*|компани\w*|организаци\w*|клиент\w*|company|customer)\s+[«\"“]?$", re.I)
_ORGANIZATION_LIST = re.compile(r"\b(?:поддержк\w*|взаимодействи\w*|работ\w*)\s+(?:\w+\s+){0,6}(?:областей|подразделений|отделов|команд)\s*[:：]", re.I)
_OUTCOME = re.compile(r"\b(?:довод\w*|довести)\b[^.!?;]*\bдо\s*$", re.I)
_QUALITY_OBJECT = re.compile(r"\b(?:контрол\w*|обеспечени\w*|повышени\w*)\s+$", re.I)
_PROGRAMMING = re.compile(r"\b(?:скрипт\w*|язык\w*|программировани\w*|scripting|programming)\b", re.I)
_INDUSTRY_TENURE = re.compile(r"\bопыт\s+работы\s+в\b.*\b\d+\s*(?:лет|год\w*)\b", re.I)
_INDEPENDENCE_MODIFIER = re.compile(r"самостоятельн(?:о|ого|ой|ую|ых|ыми|ом|ым)", re.I)
_MODIFIED_WORD = re.compile(r"\s+(?!(?:и|или|а|но)\b)[а-яё]{2,}\b", re.I)
_RUSSIAN_COMPOUND_SUFFIX = re.compile(r"[-‐‑‒–—]\s*[а-яё]", re.I)
_PLAIN_ENGLISH_WORD = re.compile(r"[A-Za-z][a-z]{2,}")
_COORDINATED_MATCH = re.compile(r"\w\s+(?:и|или|and|or)\s+\w", re.I)
_CAUSAL_LIST = re.compile(r"^\s*(?:понимани\w*|знани\w*)\s+(?:причин|последстви\w*)\b", re.I)
_SQL = re.compile(r"(?<![\w.-])SQL(?![\w.-])", re.I)
_ANALYTIC = re.compile(r"\bаналитическ(?:ие|их|ими)\s+$", re.I)
_API_TARGET = re.compile(r"\bдля\s+(?:(?:внешн|внутренн|партн[её]рск|публичн)\w*\s+)?$", re.I)
_API_INTEGRATION = re.compile(r"\bинтеграц\w*\s+(?:с\s+)?(?:llm\s+)?$", re.I)
_API_USAGE = re.compile(r"\bработ\w*\s+с\s+$", re.I)
_PARENTHESIS_GAP = re.compile(r"\s*\(\s*")

_SCOPED_TERMS = (
    (re.compile(r"\b(?:kubernetes|k8s)\b", re.I), (
        ("Kubernetes Pod", r"\bpods?\b"),
        ("Kubernetes Deployment", r"\bdeployments?\b"),
        ("Kubernetes Service", r"\bservices?\b(?!\s+(?:mesh|account|level))"),
    )),
    (re.compile(r"\bairflow\b", re.I), (
        ("Airflow DAG", r"\bdag(?:s|['’]?[аи])?\b"),
        ("Airflow operators", r"\b(?:оператор(?:ы|ов|ами)|operators?)\b"),
        ("Airflow sensors", r"\b(?:сенсор(?:ы|ов|ами)|sensors?)\b"),
    )),
    (re.compile(r"\b(?:sql|postgresql|mysql|храним\w*\s+процедур\w*)\b", re.I), (
        ("SQL VIEW", r"\bviews?\b(?!\s+(?:state|model))"),
    )),
    (re.compile(r"\blinux\b", re.I), (
        ("Процессы Linux", r"\bпроцесс(?:ы|ов)\b(?!\s+\w+)"),
        ("Контроль доступа", r"\bправа\b(?!\s+\w+)"),
    )),
)
_COMPOUND_CONSTITUENTS = {"react hooks": ("React", re.compile(r"(?<![\w.])react(?![\w.])", re.I))}

_SPECIFIC_SKILLS = {
    "контроль версий": {"git", "svn", "mercurial", "perforce"},
    "базы данных": {"реляционные базы данных", "nosql", "postgresql", "mysql", "ms sql", "sql", "mongodb", "oracle database"},
}
_DATABASE_EXAMPLES = re.compile(r"\s*(?:\(|на\s+базе\b|таки[ех]\s+как\b)\s*", re.I)


def catalog_skill_is_redundant(mention: ExpressionMention, text: str, matches: list[ExpressionMention]) -> bool:
    """Keep the explicit tool/subtype when it specifies an adjacent generic skill."""
    if mention.canonical == "информационные технологии" and _INDUSTRY_TENURE.search(text):
        return True
    if (
        mention.canonical == "самостоятельность"
        and _INDEPENDENCE_MODIFIER.fullmatch(mention.text)
        and _MODIFIED_WORD.match(text, mention.end)
    ):
        return True
    specifics = _SPECIFIC_SKILLS.get(mention.canonical)
    if not specifics:
        return False
    for specific in matches:
        if specific.start < mention.end or specific.canonical not in specifics or specific.negated:
            continue
        gap = text[mention.end:specific.start]
        is_database_example = mention.canonical == "базы данных" and _DATABASE_EXAMPLES.fullmatch(gap)
        if not gap.strip() or _PARENTHESIS_GAP.fullmatch(gap) or is_database_example:
            return True
    return False


def _belongs_to_list(text: str, clause: str, marker: re.Pattern) -> bool:
    # A new explicit qualification can follow a list in the same sentence.
    return bool(marker.search(clause) and (marker.search(text) or not infer_statement(text)))


def candidate_confirmation_issue(mention: ExpressionMention, text: str, clause: str) -> str | None:
    """Leave organization names and dependent outcomes available as evidence."""
    prefix = text[:mention.start]
    if _ORGANIZATION.search(prefix) or _belongs_to_list(text, clause, _ORGANIZATION_LIST):
        return "organization_reference"
    if mention.canonical == "api" and _API_TARGET.search(prefix):
        return "generic_api_target"
    if _PLAIN_ENGLISH_WORD.fullmatch(mention.text) and _RUSSIAN_COMPOUND_SUFFIX.match(text, mention.end):
        return "incomplete_compound"
    if mention.kind == "ner_skill" and _COORDINATED_MATCH.search(mention.text):
        return "coordinated_expressions"
    if mention.kind == "ner_skill" and _belongs_to_list(text, clause, _CAUSAL_LIST):
        return "causal_context"
    is_quality_object = mention.text.casefold().startswith("качеств") and _QUALITY_OBJECT.search(prefix)
    if _OUTCOME.search(prefix) or is_quality_object:
        return "dependent_outcome"
    return None


def specific_candidate_name(mention: ExpressionMention, text: str, clause: str, catalog_names: set[str]) -> str | None:
    if mention.text == "Go" and _PROGRAMMING.search(clause):
        return "Golang"
    if mention.canonical == "api" and "api integration" in catalog_names:
        prefix = text[:mention.start]
        if _API_INTEGRATION.search(prefix):
            return "API integration"
        if _API_USAGE.search(prefix):
            return "Работа с API"
    return None


def specific_catalog_name(mention: ExpressionMention, text: str, clause: str, catalog_names: set[str]) -> str:
    if (mention.canonical == "функции" and "аналитические функции sql" in catalog_names
            and _ANALYTIC.search(text[:mention.start]) and _SQL.search(clause)):
        return "Аналитические функции SQL"
    if mention.canonical == "автоматизация" and "автоматизация скриптами" in catalog_names and re.search(
        r"\b(?:скрипт\w*|scripting)\b", clause, re.I,
    ):
        return "Автоматизация скриптами"
    return mention.name


def scoped_skill_mentions(text: str, clause: str, catalog_names: set[str]) -> list[ExpressionMention]:
    """Interpret short terms only when their domain is named in the same statement."""
    matches = []
    for domain, terms in _SCOPED_TERMS:
        if not domain.search(clause):
            continue
        for name, pattern in terms:
            key = canonical_skill_key(name)
            if key in catalog_names:
                matches.extend(ExpressionMention(key, name, "skill", m.group(), *m.span())
                               for m in re.finditer(pattern, text, re.I))
    return _with_polarity(text, matches)


def compound_constituent(mention: ExpressionMention, catalog_names: set[str]) -> str | None:
    """A named tool can remain a skill even inside a narrower named technique."""
    constituent = _COMPOUND_CONSTITUENTS.get(mention.canonical)
    if constituent:
        name, pattern = constituent
        if canonical_skill_key(name) in catalog_names and pattern.search(mention.text):
            return name
    return None
