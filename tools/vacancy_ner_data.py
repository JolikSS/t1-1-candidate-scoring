"""Prepare and convert skill span annotations for spaCy. Run with -m."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from Parser.skill_evaluation import uploaded_files
from Parser.vacancy_discovery import discover_identifiers
from Parser.vacancy_input import extract_vacancy_text
from Parser.vacancy_ner import SKILL_LABEL, _partial_technical_name
from Parser.vacancy_parser import PROFESSIONAL_SECTIONS, SKILL_CATALOG, vacancy_training_sections
from scorer.skill_matching import skill_mentions


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _literal_spans(text: str, surfaces: list[str]):
    for surface in surfaces:
        pattern = r"(?<![\w.])" + re.escape(surface).replace(r"\ ", r"\s+") + r"(?![\w+#]|\.(?=\w))"
        for match in re.finditer(pattern, text, re.I):
            yield match.start(), match.end(), "reference_surface"


def _annotations(doc, proposals):
    accepted, unaligned = [], 0
    for start, end, source in sorted(
        proposals, key=lambda span: (span[2] != "reference_surface", span[0] - span[1], span[0])
    ):
        if any(start < current["end"] and current["start"] < end for current in accepted):
            continue
        if doc.char_span(start, end, alignment_mode="strict") is None:
            unaligned += 1
            continue
        accepted.append(
            {"start": start, "end": end, "text": doc.text[start:end], "label": SKILL_LABEL, "source": source}
        )
    return sorted(accepted, key=lambda span: span["start"]), unaligned


def prepare(args):
    import spacy

    split = read_json(args.split)
    train, validation = (set(split[name]) for name in ("train", "validation"))
    if not train or not validation or train & validation:
        raise ValueError("Train and validation must contain disjoint, nonempty document lists.")
    content = args.archive.read_bytes()
    if hashlib.sha256(content).hexdigest() != split["source_sha256"]:
        raise ValueError("Archive differs from the frozen development split.")
    data = uploaded_files([(args.archive.name, content)])
    if set(data) != train | validation:
        raise ValueError("PDF names in the archive do not match the development manifest.")
    train_terms, dev_terms = read_json(args.train_terms), read_json(args.validation_terms)
    if not set(train_terms) <= train or set(dev_terms) != validation:
        raise ValueError("Reference surfaces are assigned to the wrong split or validation is incomplete.")
    nlp = spacy.blank("ru")
    args.output.mkdir(parents=True, exist_ok=True)
    stats = {}
    for partition, files, terms in (("train", train, train_terms), ("validation", validation, dev_terms)):
        rows, unaligned = [], 0
        for name in sorted(files):
            sections = vacancy_training_sections(extract_vacancy_text(name, data[name]))
            names = terms.get(name, [])
            for section in PROFESSIONAL_SECTIONS:
                # Validation gold contains required/preferred skills. Its span projection covers only these sections.
                if partition == "validation" and section not in {"requirements", "preferred"}:
                    continue
                for text in dict.fromkeys(sections[section]):
                    doc = nlp.make_doc(text)
                    proposals = list(_literal_spans(text, names))
                    if partition == "train":
                        proposals += [(m.start, m.end, "dictionary") for m in skill_mentions(text, SKILL_CATALOG)]
                        if section in {"requirements", "preferred"}:
                            proposals += [
                                (m.start, m.end, "identifier_rule") for m in discover_identifiers(text, SKILL_CATALOG)
                            ]
                    annotations, dropped = _annotations(doc, proposals)
                    unaligned += dropped
                    rows.append({"document": name, "section": section, "text": text, "spans": annotations})
        with (args.output / f"{partition}.jsonl").open("x", encoding="utf-8") as file:
            for row in rows:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
        stats[partition] = {
            "documents": len(files),
            "lines": len(rows),
            "spans": sum(len(row["spans"]) for row in rows),
            "unaligned_proposals": unaligned,
        }
    print(json.dumps(stats))


def convert(args):
    import spacy
    from spacy.tokens import DocBin

    nlp = spacy.blank("ru")
    output = DocBin()
    rows = 0
    for line in args.annotations.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        doc = nlp.make_doc(row["text"])
        spans = []
        for span in row["spans"]:
            value = doc.char_span(span["start"], span["end"], label=SKILL_LABEL, alignment_mode="strict")
            if value is None or value.text != span["text"] or span["label"] != SKILL_LABEL:
                raise ValueError(f"Invalid annotation in {row['document']} at offset {span['start']}.")
            spans.append(value)
        missing = []
        for span in row.get("unlabeled_spans", []):
            value = doc.char_span(span["start"], span["end"], alignment_mode="strict")
            if value is None or value.text != span["text"]:
                raise ValueError(f"Invalid unlabeled span in {row['document']} at offset {span['start']}.")
            missing.append(value)
        doc.set_ents(spans, missing=missing)
        output.add(doc)
        rows += 1
    if not rows:
        raise ValueError("No annotated lines.")
    with args.output.open("xb") as file:
        file.write(output.to_bytes())
    print(f"Converted {rows} annotated lines into {args.output}")


def mask_weak_annotations(args):
    """Exclude weak labels from training supervision without turning them into negatives."""
    split = read_json(args.split)
    train = set(split["train"])
    if not train or train & set(split["validation"]):
        raise ValueError("Expected disjoint training and validation documents.")
    rows = [json.loads(line) for line in args.annotations.read_text(encoding="utf-8").splitlines()]
    if not rows or any(row["document"] not in train and row["document"] != "augmentation" for row in rows):
        raise ValueError("Annotations must come from training documents or training augmentation.")
    masked = 0
    for row in rows:
        kept, unknown = [], list(row.get("unlabeled_spans", []))
        for span in row["spans"]:
            if span["source"] == "identifier_rule" or re.search(r"[,;:!?]", span["text"]) or _partial_technical_name(
                row["text"], span["start"], span["end"],
            ):
                unknown.append({key: span[key] for key in ("text", "start", "end")})
                masked += 1
            else:
                kept.append(span)
        row["spans"] = kept
        if unknown:
            row["unlabeled_spans"] = unknown
    with args.output.open("x", encoding="utf-8") as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps({"rows": len(rows), "masked_spans": masked}))


def overlay_reviewed_annotations(args):
    """Replace reviewed lines by document, section and exact text."""
    split = read_json(args.split)
    train = set(split["train"])
    if not train or train & set(split["validation"]):
        raise ValueError("Expected disjoint training and validation documents.")
    base = [json.loads(line) for line in args.annotations.read_text(encoding="utf-8").splitlines()]
    reviewed = [json.loads(line) for line in args.reviewed.read_text(encoding="utf-8").splitlines()]
    if not base or any(row["document"] not in train and row["document"] != "augmentation" for row in base):
        raise ValueError("Base annotations must come from training documents or training augmentation.")
    if not reviewed or any(row["document"] not in train for row in reviewed):
        raise ValueError("Reviewed lines must come from training documents.")

    def key(row):
        return row["document"], row["section"], row["text"]

    replacements = {key(row): row for row in reviewed}
    matched = {key(row) for row in base} & replacements.keys()
    if (len(replacements) != len(reviewed) or matched != replacements.keys()
            or sum(key(row) in replacements for row in base) != len(matched)):
        raise ValueError("Each reviewed line must uniquely identify a line in the base annotations.")
    with args.output.open("x", encoding="utf-8") as output:
        for row in base:
            output.write(json.dumps(replacements.get(key(row), row), ensure_ascii=False) + "\n")
    print(json.dumps({"rows": len(base), "reviewed_lines": len(matched)}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    preparation = commands.add_parser("prepare")
    for name in ("archive", "split", "train_terms", "validation_terms", "output"):
        preparation.add_argument(name, type=Path)
    preparation.set_defaults(run=prepare)
    conversion = commands.add_parser("convert")
    conversion.add_argument("annotations", type=Path)
    conversion.add_argument("output", type=Path)
    conversion.set_defaults(run=convert)
    review = commands.add_parser("mask-weak")
    for name in ("split", "annotations", "output"):
        review.add_argument(name, type=Path)
    review.set_defaults(run=mask_weak_annotations)
    overlay = commands.add_parser("overlay-reviewed")
    for name in ("split", "annotations", "reviewed", "output"):
        overlay.add_argument(name, type=Path)
    overlay.set_defaults(run=overlay_reviewed_annotations)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
