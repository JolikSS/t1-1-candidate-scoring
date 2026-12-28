"""Deterministic tokenization, morphology, aliases and feature generation."""
from __future__ import annotations

import platform
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from functools import lru_cache
from importlib.metadata import PackageNotFoundError, version

from .config import CONFIGS, CONFIG_BY_NAME, DEFAULT_CONFIG, TfidfConfig
from .dictionary import ACTIVITY_VERBS, DISPLAY_NAMES, SKILL_ALIASES, EXTRA_TOKEN_FORMS

EXPRESSION_PROFILE = "expressions-v1"
LEMMA_PROFILE = "lemmas-ru-en-v2"
BIGRAM_PROFILE = "lemmas-bigrams-v3"
CHAR_PROFILE = "lemmas-char-v3"
CANONICAL_PROFILE = "lemmas-canonical-v3"
EXPERIMENTAL_PROFILES = (BIGRAM_PROFILE, CHAR_PROFILE, CANONICAL_PROFILE)
FEATURE_PROFILES = (EXPRESSION_PROFILE, LEMMA_PROFILE, *EXPERIMENTAL_PROFILES)
_RUSSIAN = re.compile(r"[а-яё]+\Z", re.I)
_ENGLISH = re.compile(r"[a-z]+\Z", re.I)
_NEGATIONS = {"не", "нет", "not", "no", "never", "without"}


def runtime_versions():
    result = {"python": platform.python_version()}
    for name in ("numpy", "scikit-learn", "simplemma", "pymorphy3"):
        try:
            result[name] = version(name)
        except PackageNotFoundError:
            result[name] = None
    return result


@lru_cache(maxsize=50000)
def lemma(word: str) -> str:
    if len(word) < 3 or word in _NEGATIONS:
        return word
    language = "ru" if _RUSSIAN.fullmatch(word) else "en" if _ENGLISH.fullmatch(word) else None
    if language is None:
        return word
    import simplemma

    return simplemma.lemmatize(word, lang=language).casefold().replace("ё", "е")

MINIMAL_STOP = frozenset('и в во на с со по для от до из за а но или что я мы вы он она они the and for with from to of a an is are be as or by this that we you'.split())
# Preserve .NET, C++, C#, Node.js, CI/CD; a trailing period is punctuation.
WORD = re.compile(r'\.?[^\W_]+(?:[./-][^\W_]+)*(?:[+#]+)?', re.U)
BOUNDARY = re.compile(r'[\n;!?]|\.(?=\s|$)')
NEGATIONS = frozenset(('не', 'нет', 'без', 'not', 'no', 'never', 'without'))


@lru_cache(maxsize=2)
def stop_set(morphology):
    return (MINIMAL_STOP | (frozenset(map(lemma, MINIMAL_STOP)) if morphology == 'lemma' else frozenset())) - NEGATIONS


@dataclass(frozen=True)
class ResidualAnalyzer:
    morphology: str
    stop_words: str

    def __call__(self, fragment):
        result = []
        stops = stop_set(self.morphology) if self.stop_words == 'minimal' else frozenset()
        for part in BOUNDARY.split(fragment):
            words = []
            for match in WORD.finditer(part):
                word = match.group().casefold().replace('ё', 'е')
                if word in stops or word.isdecimal():
                    continue
                if self.morphology == 'lemma' and word not in NEGATIONS:
                    word = lemma(word)
                if word not in stops:
                    words.append(word)
            result.extend('word:' + word for word in words)
            result.extend('phrase:' + a + ' ' + b for a, b in zip(words, words[1:]))
        return result

TOKEN = re.compile(r"\w+|[^\w\s]", re.UNICODE)
RUSSIAN = re.compile(r"[а-яё]", re.I)
_RIGHT_BOUNDARY = re.compile(r"[\w+#]|\.(?=\w)")
_LIST_JOINERS = {"и", "или", ","}
_ACTION_NOUNS = {
    "разработка", "оптимизация", "поддержка", "проектирование", "планирование", "функционирование",
    "настройка", "обслуживание", "администрирование", "эксплуатация", "тестирование", "сопровождение",
}


@lru_cache(maxsize=1)
def morphology():
    import pymorphy3

    return pymorphy3.MorphAnalyzer()


@lru_cache(maxsize=50000)
def parsed_word(word):
    return morphology().parse(word.casefold().replace("ё", "е"))[0]


@lru_cache(maxsize=100000)
def token_key(value):
    value = value.casefold().replace("ё", "е")
    if RUSSIAN.search(value) and value.isalpha():
        parsed = parsed_word(value)
        normalized = parsed.normal_form if parsed.is_known or parsed.tag.POS == "ADJF" else lemma(value)
        # Some dictionary entries resolve an adjective to its implied noun
        # (e.g. английский -> язык). That is not safe skill equivalence.
        return normalized if normalized[:3] == value[:3] else value
    return value


@lru_cache(maxsize=64)
def alias_index(entries):
    index = {}
    for key, name, aliases, requested in entries:
        for alias in aliases:
            if not RUSSIAN.search(alias):
                continue
            tokens = tuple(token_key(m.group()) for m in TOKEN.finditer(alias))
            if tokens:
                index.setdefault(tokens[0], []).append((tokens, key, name, requested))
    return index


def morphological_candidates(text, entries):
    if not RUSSIAN.search(text):
        return []
    index = alias_index(entries)
    tokens = list(TOKEN.finditer(text))
    keys = [token_key(m.group()) for m in tokens]
    result = []
    for offset, first in enumerate(keys):
        for sequence, key, name, requested in index.get(first, ()):
            end = offset + len(sequence)
            if tuple(keys[offset:end]) != sequence:
                continue
            left, right = tokens[offset].start(), tokens[end - 1].end()
            if left and re.match(r"[\w.]", text[left - 1]):
                continue
            if _RIGHT_BOUNDARY.match(text, right):
                continue
            result.append((left, left - right, 10000, key, name, right, requested))
    return result


def coordinated_candidates(text, entries):
    """Recover a shared noun in coordinated or consecutive adjectives.

    The short span covers the first modifier; the required shared noun must
    occur after another agreeing modifier in the same bounded noun group.
    This keeps the second skill's full span available to normal matching.
    """
    if not RUSSIAN.search(text):
        return []
    words = list(TOKEN.finditer(text))
    keys = [token_key(m.group()) for m in words]
    index = alias_index(entries)
    result = []
    for offset, first in enumerate(keys):
        if first not in index or not RUSSIAN.search(words[offset].group()) or parsed_word(words[offset].group()).tag.POS != "ADJF":
            continue
        for sequence, key, name, requested in index.get(first, ()):
            if len(sequence) != 2:
                continue
            for noun in range(offset + 2, min(offset + 8, len(words))):
                if keys[noun] != sequence[1]:
                    continue
                middle = keys[offset + 1 : noun]
                modifiers = [value for value in middle if value not in _LIST_JOINERS]
                if not modifiers or any(parsed_word(value).tag.POS != "ADJF" for value in modifiers):
                    continue
                if any(
                    not text[words[i].end() : words[i + 1].start()].isspace()
                    for i in range(offset, noun)
                    if keys[i + 1] != "," and keys[i] != ","
                ):
                    continue
                left, right = words[offset].start(), words[offset].end()
                result.append((left, left - right, 10001, key, name, right, requested))
                break
    for actions, target in _action_lists(words, keys):
        for offset in actions[:-1]:
            for sequence, key, name, requested in index.get(keys[offset], ()):
                tail = sequence[1:]
                if tail and tuple(keys[target:target + len(tail)]) == tail:
                    left, right = words[offset].start(), words[offset].end()
                    result.append((left, left - right, 10001, key, name, right, requested))
    return result


def _action_lists(tokens, keys):
    """Find a list of verbal nouns followed by their first dependent token."""
    offset = 0
    while offset < len(keys):
        if keys[offset] not in _ACTION_NOUNS:
            offset += 1
            continue
        actions = [offset]
        case = parsed_word(tokens[offset].group()).tag.case
        target = offset + 1
        while target + 1 < len(keys) and keys[target] in _LIST_JOINERS:
            item = target + 1
            if keys[target] == "," and keys[item] in {"и", "или"}:
                item += 1
            if item >= len(keys) or keys[item] not in _ACTION_NOUNS or parsed_word(tokens[item].group()).tag.case != case:
                break
            actions.append(item)
            target = item + 1
        if len(actions) > 1 and target < len(keys):
            yield actions, target
        offset = target


def coordinated_spans(text, *, shared_action_starts=()):
    """Do not split the shared head away during requirement classification."""
    adjective = r"[а-яё]+(?:ый|ий|ой|ая|яя|ое|ее|ые|ие|ых|их|ого|его|ому|ему|ыми|ими|ую|юю)"
    pattern = r"\b" + adjective + r"(?:\s*,\s*" + adjective + r")*\s+(?:и|или)\s+" + adjective + r"\s+[а-яё]+\b"
    for match in re.finditer(pattern, text, re.I):
        words = re.findall(r"[а-яё]+", match.group(), re.I)
        modifiers = [word for word in words[:-1] if word.casefold() not in {"и", "или"}]
        if all(parsed_word(word).tag.POS == "ADJF" for word in modifiers) and parsed_word(words[-1]).tag.POS == "NOUN":
            yield match.span()
    if shared_action_starts:
        tokens = list(TOKEN.finditer(text))
        keys = [token_key(m.group()) for m in tokens]
        for actions, _ in _action_lists(tokens, keys):
            if any(tokens[index].start() in shared_action_starts for index in actions[:-1]):
                yield tokens[actions[0]].start(), tokens[actions[-1]].end()

_ALIAS_TO_CANONICAL = {alias: key for key, variants in SKILL_ALIASES.items() for alias in (key, *variants)}
_STRONG_BREAK = re.compile(r"[;!?\n]|\.(?=\s|$)|\s+(?:а(?!\s+также\b)|но|однако|but|however)\s+", re.I)
_LIST_BREAK = re.compile(r",|\s+(?:и|а\s+также|and|as\s+well\s+as)\s+", re.I)
_NEGATIVE = {
    "requirement": re.compile(
        r"\b(?:не\s+(?:требу(?:ется|ются)|обязател(?:ен|ьн(?:о|а|ы))|нуж(?:ен|на|но|ны)|"
        r"явля(?:ется|ются)\s+обязательн(?:ым|ыми))|необязател(?:ен|ьн(?:о|а|ы))|"
        r"not\s+(?:required|mandatory|necessary)|обучим|научим|обучаем\s+с\s+нуля|"
        r"we\s+(?:will\s+)?teach)\b", re.I,
    ),
    "experience": re.compile(
        r"\b(?:не\s+(?:знаю|владею|использу\w*|работа\w*|имею|знаком\w*|освоил\w*|"
        r"разрабатыва\w*|администрирова\w*|настраива\w*|разворачивал\w*)|"
        r"(?:нет|без)\s+(?:опыта|знаний|навыков)|(?:опыта|знаний|навыков)\s+нет|без|"
        r"(?:no|without)\s+(?:experience|knowledge|skills)|"
        r"(?:not|never)\s+(?:proficient|experienced|familiar|used|use|know|worked|developed|built|configured|administered)|"
        r"(?:do\s+not|don't)\s+(?:know|use))\b", re.I,
    ),
}
_POSITIVE = re.compile(
    r"\b(?:знаю|владею|использу\w*|работаю|работал[аи]?|разрабатыва\w*|администрирова\w*|"
    r"настраива\w*|know|use|used|worked|experienced|developed|built|configured|administered)\b", re.I,
)
_ACTIVITIES = {
    key: re.compile(r"\b(?:" + verbs + r")\s+(?:(?:на|с|of|with|using|in)\s+)?$", re.I)
    for key, verbs in ACTIVITY_VERBS.items()
}
_API = re.compile(r"(?<![\w.])(?:api|апи)(?!\w)", re.I)
# Major numbers in these names are versions, unlike distinct products ROS2,
# HTTP2 or IPv6. Specific version constraints stay in the source evidence.
VERSIONED_SKILLS = frozenset({
    "java", "python", "php", "c++", "c#", ".net", "asp.net core", "node.js",
    "react", "vue", "angular", "nuxt", "next.js", "django", "flask", "spring boot",
    "postgresql", "mysql", "html", "css",
})
COORDINATED_TESTS = re.compile(
    r"\b(unit|юнит)[-–—]\s+и\s+интеграционн(?:ые|ых|ыми)\s+тест(?:ы|ов|ами|ах)\b", re.I,
)


@dataclass(frozen=True)
class ExpressionMention:
    canonical: str
    name: str
    kind: str
    text: str
    start: int
    end: int
    section: str = ""
    negated: bool = False
    negation_kind: str | None = None
    cue: str = ""

    @property
    def feature(self) -> str:
        return self.kind + ":" + self.canonical


@lru_cache(maxsize=16384)
def canonical_skill_key(skill: str) -> str:
    key = " ".join(skill.casefold().replace("ё", "е").split())
    key = re.sub(r"\s*([./])\s*", r"\1", key)
    if re.fullmatch(r"python\s*[23](?:\.\d+){0,3}", key):
        return "python"
    return _ALIAS_TO_CANONICAL.get(key, key)


def _alias_pattern(alias: str) -> str:
    parts = [part for part in re.split(r"(\s+|[./])", alias) if part]
    expression = ""
    for index, part in enumerate(parts):
        if part.isspace():
            expression += r"\s+"
        elif part in {".", "/"}:
            expression += (r"\s*" if index else "") + re.escape(part)
            expression += r"\s*" if index < len(parts) - 1 else ""
        else:
            if part.isascii():
                twins = {"a": "а", "c": "с", "e": "е", "o": "о", "p": "р", "x": "х", "k": "к", "m": "м", "t": "т", "b": "в", "h": "н"}
                expression += "".join("[" + ch + twins[ch.lower()] + "]" if ch.lower() in twins else re.escape(ch) for ch in part)
            else:
                expression += re.escape(part).replace("е", "[её]")
            expression = expression.replace(r"\-", "[-‐‑‒–—]")
    return r"(?<![\w.])" + expression + r"(?![\w+#]|\.(?=\w))"


def _catalog(skills: Iterable[str]) -> tuple[str, ...]:
    return tuple(" ".join(skill.split()) for skill in skills if isinstance(skill, str) and skill.strip())


@lru_cache(maxsize=128)
def _patterns(catalog: tuple[str, ...]) -> tuple[tuple[str, str, re.Pattern, bool], ...]:
    result = []
    seen = set()
    # Known compound technologies also protect their spans when not requested:
    # requesting only JS must not find it inside 'Node . JS'.
    requested = {canonical_skill_key(value) for value in catalog}
    protected = tuple(key for key in SKILL_ALIASES if any(char in key for char in ".+#/"))
    for value in (*catalog, *protected):
        key = canonical_skill_key(value)
        if key in seen:
            continue
        seen.add(key)
        aliases = tuple(dict.fromkeys((key, *SKILL_ALIASES.get(key, ()))))
        alternatives = sorted((_alias_pattern(alias) for alias in aliases), key=len, reverse=True)
        for form in EXTRA_TOKEN_FORMS.get(key, ()):
            expression = ""
            for index, token in enumerate(form):
                if index:
                    expression += r"\s*" if token == "-" or form[index - 1] == "-" else r"\s+"
                expression += r"(?:" + (r"[-‐‑‒–—]" if token == "-" else token) + ")"
            alternatives.append(r"(?<![\w.])" + expression + r"(?![\w+#]|\.(?=\w))")
        if key == "python":
            alternatives.insert(0, r"(?<![\w.])python\s*[23](?:\.\d+){0,3}(?![\w.])")
        if key in VERSIONED_SKILLS:
            ending = r"(?![\w+#]|\.(?=\w))"
            suffix = r"\s*(?:v(?:ersion)?\s*)?\d{1,2}(?:\.\d{1,3}){0,3}(?![\w+#]|\.(?=\w))"
            alternatives[:0] = [_alias_pattern(alias).removesuffix(ending) + suffix for alias in aliases]
        result.append((key, DISPLAY_NAMES.get(key, value), re.compile("|".join(alternatives), re.I), key in requested))
    return tuple(result)


# Cheap necessary-condition check before running the full regular expression.
_SEARCH_TRANSLATION = str.maketrans(
    "асеёорхкмтвнı", "aceeopxkmtbhi"
)


def _search_text(text):
    return text.replace("İ", "i").casefold().translate(_SEARCH_TRANSLATION)


@lru_cache(maxsize=4096)
def _skill_anchors(key):
    # Additional regex forms may not contain any of the literal aliases.
    if key in EXTRA_TOKEN_FORMS:
        return ()
    anchors = []
    for alias in (key, *SKILL_ALIASES.get(key, ())):
        part = re.search(r"[a-zA-Zа-яА-ЯёЁ0-9]{2,}", alias)
        if part is None:
            return ()
        anchors.append(_search_text(part.group()[:4]))
    return tuple(dict.fromkeys(anchors))


@lru_cache(maxsize=2048)
def _cached_raw_mentions(text: str, catalog: tuple[str, ...], section: str) -> tuple[ExpressionMention, ...]:
    candidates = []
    normalized = _search_text(text)
    for priority, (key, name, pattern, requested) in enumerate(_patterns(catalog)):
        anchors = _skill_anchors(key)
        if anchors and not any(anchor in normalized for anchor in anchors):
            continue
        for match in pattern.finditer(text):
            candidates.append((match.start(), -len(match.group()), priority, key, name, match.end(), requested))
    entries = tuple((key, name, (key, *SKILL_ALIASES.get(key, ())), requested)
                    for key, name, _, requested in _patterns(catalog))
    candidates.extend(morphological_candidates(text, entries))
    candidates.extend(coordinated_candidates(text, entries))
    if any(canonical_skill_key(name) == "unit testing" for name in catalog):
        for match in COORDINATED_TESTS.finditer(text):
            start, end = match.span(1)
            candidates.append((start, start - end, -1, "unit testing", "Unit testing", end, True))
    result = []
    occupied_until = -1
    for start, _, _, key, name, end, requested in sorted(candidates):
        if start < occupied_until:
            continue
        if requested:
            result.append(ExpressionMention(key, name, "skill", text[start:end], start, end, section))
        occupied_until = end
    return tuple(result)


def _raw_mentions(text: str, catalog: tuple[str, ...], section: str) -> list[ExpressionMention]:
    # Return a fresh list; cached immutable mentions cannot be mutated by callers.
    return list(_cached_raw_mentions(text, catalog, section))


def _spans(text: str, separator: re.Pattern, offset: int = 0) -> Iterator[tuple[int, int]]:
    start = 0
    for match in separator.finditer(text):
        if text[start:match.start()].strip():
            yield offset + start, offset + match.start()
        start = match.end()
    if text[start:].strip():
        yield offset + start, offset + len(text)


def _with_polarity(text: str, mentions: list[ExpressionMention]) -> list[ExpressionMention]:
    if not mentions or not any(pattern.search(text) for pattern in _NEGATIVE.values()):
        return mentions
    # Mentions are ordered; walk them once instead of rescanning every clause.
    mentions = sorted(mentions, key=lambda mention: mention.start)
    cursor = 0
    result = {}
    for clause_start, clause_end in _spans(text, _STRONG_BREAK):
        inherited = None
        unbound = []
        for start, end in _spans(text[clause_start:clause_end], _LIST_BREAK, clause_start):
            while cursor < len(mentions) and mentions[cursor].start < start:
                cursor += 1
            first = cursor
            while cursor < len(mentions) and mentions[cursor].start < end:
                cursor += 1
            contained = mentions[first:cursor]
            part = text[start:end]
            negative = [(match.start(), match.end(), kind, match.group())
                        for kind, pattern in _NEGATIVE.items() for match in pattern.finditer(part)]
            positive = [match for match in _POSITIVE.finditer(part)
                        if not any(left <= match.start() < right for left, right, _, _ in negative)]
            previous_state = inherited or (False, None, "")
            prefix_boundary = None
            if negative:
                cue_start, cue_end, kind, cue = min(negative)
                state = (True, kind, cue)
                if any(mention.start >= start + cue_end for mention in contained):
                    prefix_boundary = start + cue_start
                    if any(match.end() <= cue_start for match in positive):
                        previous_state = (False, None, "")
                elif inherited is None and any(mention.end <= start + cue_start for mention in contained):
                    for mention in unbound:
                        result[mention.start] = replace(mention, negated=True, negation_kind=kind, cue=cue)
                    unbound = []
                inherited = state
            elif positive:
                inherited = (False, None, "")
                state = inherited
            else:
                state = inherited or (False, None, "")
                if inherited is None:
                    unbound.extend(contained)
            for mention in contained:
                applied = previous_state if prefix_boundary is not None and mention.end <= prefix_boundary else state
                result[mention.start] = replace(mention, negated=applied[0], negation_kind=applied[1], cue=applied[2])
    return [result.get(mention.start, mention) for mention in mentions]


def extract_skill_mentions(text: str, skill_catalog: Iterable[str], *, section: str = "") -> list[ExpressionMention]:
    """Return non-overlapping mentions with offsets into the original text."""
    return _with_polarity(text, _raw_mentions(text, _catalog(skill_catalog), section))


def extract_professional_expressions(
    text: str, skill_catalog: Iterable[str], *, section: str = "",
) -> list[ExpressionMention]:
    skills = _raw_mentions(text, _catalog(skill_catalog), section)
    # Generic API is an activity target, not an inferred REST API skill.
    api_targets = [ExpressionMention("api", "API", "target", match.group(), match.start(), match.end(), section)
                   for match in _API.finditer(text)
                   if not any(mention.start <= match.start() < mention.end for mention in skills)]
    targets = _with_polarity(text, sorted([*skills, *api_targets], key=lambda mention: mention.start))
    result = [mention for mention in targets if mention.kind == "skill"]
    for target in targets:
        window_start = max(0, target.start - 160)
        start = max((match.end() for match in _STRONG_BREAK.finditer(text, window_start, target.start)), default=window_start)
        prefix = text[start:target.start]
        for activity, pattern in _ACTIVITIES.items():
            match = pattern.search(prefix)
            if match:
                activity_start = start + match.start()
                result.append(replace(target, canonical=activity + ":" + target.canonical,
                                      name=activity + ": " + target.name, kind="activity", start=activity_start,
                                      text=text[activity_start:target.end]))
    return sorted(result, key=lambda mention: (mention.start, -mention.end, mention.kind))


def normalize_professional_text(text: str, skill_catalog: Iterable[str]) -> str:
    """Replace skill aliases only; retain unknown text, punctuation and negation."""
    result = []
    end = 0
    for mention in extract_skill_mentions(text, skill_catalog):
        result.extend((text[end:mention.start], mention.name))
        end = mention.end
    return "".join([*result, text[end:]])


def professional_features(text: str, skill_catalog: Iterable[str], *, include_negated: bool = False) -> list[str]:
    """Ready-made IDs for a future TF-IDF analyzer, not the old token regex.

    Actual occurrence frequencies are preserved. Negative mentions never
    produce positive IDs; optional negative IDs use a separate prefix.
    """
    result = []
    for mention in extract_professional_expressions(text, skill_catalog):
        if not mention.negated:
            result.append(mention.feature)
        elif include_negated:
            result.append("negated:" + mention.feature)
    return result

@lru_cache(maxsize=16)
def _matchers(catalog: tuple[str, ...]):
    try:
        import spacy
        from spacy.matcher import Matcher, PhraseMatcher
    except ImportError as exc:
        raise RuntimeError("Для spaCy установите requirements-skills.txt.") from exc
    nlp = spacy.blank("ru")
    phrases = PhraseMatcher(nlp.vocab, attr="LOWER")
    rules = Matcher(nlp.vocab)
    names = {canonical_skill_key(name): name for name in catalog}
    protected = {key: DISPLAY_NAMES.get(key, key) for key in SKILL_ALIASES if any(c in key for c in ".+#/")}
    for key, name in {**protected, **names}.items():
        aliases = dict.fromkeys((key, name, *SKILL_ALIASES.get(key, ())))
        phrases.add(key, [nlp.make_doc(alias.lower().replace("ё", "е")) for alias in aliases])
    patterns = {
        "python": [[{"LOWER": {"REGEX": r"^python[23](?:\.\d+){0,3}$"}}],
                   [{"LOWER": "python"}, {"LOWER": {"REGEX": r"^[23](?:\.\d+){0,3}$"}}]],
        "node.js": [[{"LOWER": "node"}, {"TEXT": "."}, {"LOWER": "js"}]],
        "многопоточность": [[{"LOWER": {"REGEX": "^многопоточн(?:ое|ого|ым|ом)$"}},
                             {"LOWER": {"REGEX": "^программировани(?:е|я|ем|и)$"}}]],
        "структуры данных": [[{"LOWER": {"REGEX": "^структур(?:ы|ами|ах)?$"}}, {"LOWER": "данных"}]],
        "unit testing": [[{"LOWER": {"REGEX": "^(?:unit|юнит)[-–—]?$"}}, {"TEXT": "-", "OP": "?"},
                          {"LOWER": "и"}, {"LOWER": {"REGEX": "^интеграционн"}},
                          {"LOWER": {"REGEX": "^тест(?:ы|ов|ами|ах)$"}}]],
        "integration testing": [[{"LOWER": {"REGEX": "^интеграционн(?:ые|ых|ыми)$"}},
                                 {"LOWER": {"REGEX": "^тест(?:ы|ов|ами|ах)$"}}]],
    }
    for key, values in patterns.items():
        if key in names or key in protected:
            rules.add(key, values)
    return nlp, phrases, rules, names


def extract_spacy_mentions(text: str, catalog: list[str], *, section: str = "") -> list[ExpressionMention]:
    values = tuple(name for name in catalog if isinstance(name, str) and name.strip())
    nlp, phrases, rules, names = _matchers(values)
    # Lower/ё normalization is length-preserving, so evidence retains original offsets.
    normalized = text.lower().replace("ё", "е").translate(str.maketrans("‐‑‒–—", "-----"))
    doc = nlp.make_doc(normalized)
    candidates = []
    # Share bounded inflection and punctuation-sensitive forms. PhraseMatcher
    # sees different tokens when exported names have spaces around dots or slashes.
    for key, _, pattern, _ in _patterns(values):
        if key in EXTRA_TOKEN_FORMS or key in VERSIONED_SKILLS or "." in key or "/" in key:
            candidates.extend((m.start(), m.start() - m.end(), key, m.end()) for m in pattern.finditer(text))
    for matcher in (phrases, rules):
        for match_id, start, end in matcher(doc):
            key = nlp.vocab.strings[match_id]
            if matcher is rules and key == "unit testing":
                end = start + 1
            left, right = doc[start].idx, doc[end - 1].idx + len(doc[end - 1])
            # A token boundary alone must not allow C in C++ or JS in Node.js.
            if left and (text[left - 1].isalnum() or text[left - 1] in "_."):
                continue
            if right < len(text) and (text[right].isalnum() or text[right] in "_+#"
                                     or (text[right] == "." and right + 1 < len(text) and text[right + 1].isalnum())):
                continue
            candidates.append((left, -(right - left), key, right))
    entries = tuple((key, name, (key, *SKILL_ALIASES.get(key, ())), True) for key, name in names.items())
    candidates.extend((left, length, key, right)
                      for left, length, _, key, _, right, _ in [*morphological_candidates(text, entries), *coordinated_candidates(text, entries)])
    result, occupied = [], -1
    for start, _, key, end in sorted(set(candidates)):
        if start < occupied:
            continue
        if key in names:
            result.append(ExpressionMention(key, names[key], "skill", text[start:end], start, end, section))
        occupied = end
    return _with_polarity(text, result)

def skill_mentions(text: str, skill_catalog: list[str], *, backend: str = "regex"):
    if backend == "spacy":
        return extract_spacy_mentions(text, skill_catalog)
    if backend == "regex":
        return extract_skill_mentions(text, skill_catalog)
    raise ValueError("Неизвестный backend навыков: " + backend)


def find_skill_mentions(text: str, skill_catalog: list[str], *, backend: str = "regex") -> list[str]:
    """Return catalog names in the existing order, without negative experience.

    Requirement negations remain visible to the vacancy qualifier classifier,
    as in the original API. New feature preparation must use the structured
    extractor/professional_features, which exclude them from positive features.
    """
    mentions = skill_mentions(text, skill_catalog, backend=backend)
    positive = {mention.canonical for mention in mentions
                if not mention.negated or mention.negation_kind == "requirement"}
    result, seen = [], set()
    for value in skill_catalog:
        if not isinstance(value, str) or not value.strip():
            continue
        name = " ".join(value.split())
        key = canonical_skill_key(name)
        if key in positive and key not in seen:
            result.append(name)
            seen.add(key)
    return result

def unigrams(text):
    """The v6 Minimal token stream, without generating discarded bigrams."""
    return ['word:' + word for part in BOUNDARY.split(text)
            for match in WORD.finditer(part)
            if not (word := match.group().casefold().replace('ё', 'е')).isdecimal()]


@dataclass(frozen=True)
class Analyzer:
    catalog: tuple[str, ...]
    # Retain the constructor signature for existing imports; TF is not tokenization.
    config: TfidfConfig = DEFAULT_CONFIG

    def __call__(self, text):
        if not any(pattern.search(text) for pattern in _NEGATIVE.values()):
            return unigrams(text)
        features, end = [], 0
        for mention in extract_skill_mentions(text, self.catalog):
            if mention.negated:
                features.extend(unigrams(text[end:mention.start]))
                end = mention.end
        features.extend(unigrams(text[end:]))
        return features


def base_analyzer(catalog, *, cache_size=2048, config=DEFAULT_CONFIG):
    return lru_cache(maxsize=cache_size)(Analyzer(tuple(catalog), config))


def configured_vectorizer(config, catalog, *, base=None):
    from sklearn.feature_extraction.text import TfidfVectorizer

    return TfidfVectorizer(
        analyzer=base if base is not None else Analyzer(tuple(catalog), config),
        token_pattern=None, lowercase=False, sublinear_tf=config.sublinear_tf,
        smooth_idf=True, norm='l2', min_df=config.min_df, max_df=config.max_df,
    )


STOP_WORDS, _WORD, _BOUNDARY = MINIMAL_STOP, WORD, BOUNDARY

TFIDF_PREPARATION_VERSION = 'tfidf-rules-7.0'


def preparation_version(profile=EXPRESSION_PROFILE):
    return TFIDF_PREPARATION_VERSION


@dataclass(frozen=True)
class ProfessionalAnalyzer:
    catalog: tuple[str, ...]
    profile: str = EXPRESSION_PROFILE

    def __post_init__(self):
        if self.profile not in FEATURE_PROFILES:
            raise ValueError('Unknown feature profile')

    def __call__(self, text):
        return Analyzer(self.catalog)(text)
