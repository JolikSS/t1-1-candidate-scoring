"""Evaluate native JSON skill references on PDF/TXT/ZIP without a database."""

import argparse
import json
from pathlib import Path

from Parser.skill_evaluation import evaluate_uploads, reference_rows, uploaded_files
from Parser.vacancy_ner import load_vacancy_skill_model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("references", type=Path)
    parser.add_argument("documents", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("regex", "spacy"), default="regex")
    parser.add_argument("--array-kind", choices=("vacancy", "resume"), default="vacancy")
    parser.add_argument("--known-only", action="store_true", help="Только проверенный словарь, без новых названий технологий в вакансиях.")
    parser.add_argument("--phrases", action="store_true", help="Расширенный поиск русских выражений; сравнивайте precision.")
    parser.add_argument("--ner-model", type=Path, help="Каталог обученной модели навыков spaCy")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--ner-only", action="store_true", help="Проверить вклад одной модели в поиск навыков вакансии.")
    mode.add_argument("--compare-ner", action="store_true", help="Сравнить правила, модель и сочетание на тех же PDF/TXT.")
    args = parser.parse_args()
    if args.known_only and args.phrases:
        parser.error("--known-only и --phrases несовместимы.")
    if (args.ner_only or args.compare_ner) and not args.ner_model:
        parser.error("Укажите --ner-model.")
    if args.known_only and args.ner_model:
        parser.error("--known-only ограничивает поиск словарём и несовместим с --ner-model.")
    if args.output.resolve() in {args.references.resolve(), args.documents.resolve()}:
        parser.error("Отчёт не должен перезаписывать входные файлы.")
    try:
        refs, rows = reference_rows(
            uploaded_files([(args.references.name, args.references.read_bytes())], references=True),
            array_kind=args.array_kind,
        )
        files = uploaded_files([(args.documents.name, args.documents.read_bytes())])
        model = load_vacancy_skill_model(args.ner_model) if args.ner_model else None
        options = {
            "backend": args.backend,
            "discover_unknown": not args.known_only,
            "discover_phrases": args.phrases,
        }
        if args.compare_ner or args.ner_only:
            if any(ref["kind"] != "vacancy" for ref in refs):
                raise ValueError("Для сравнения обученной модели используйте эталоны вакансий.")
        if args.compare_ner:
            variants = {
                "rules": evaluate_uploads(refs, rows, files, **options),
                "ner": evaluate_uploads(refs, rows, files, **options, ner_model=model, ner_only=True),
                "hybrid": evaluate_uploads(refs, rows, files, **options, ner_model=model),
            }
            report = {"schema_version": "vacancy-ner-comparison-v1", "variants": variants}
            values = {name: {metric: result[metric] for metric in ("micro_detection", "micro_requirements")}
                      for name, result in variants.items()}
        else:
            report = evaluate_uploads(refs, rows, files, **options, ner_model=model, ner_only=args.ner_only)
            values = report["micro_detection"]
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(values, ensure_ascii=False))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(2, str(exc) + "\n")


if __name__ == "__main__":
    main()
