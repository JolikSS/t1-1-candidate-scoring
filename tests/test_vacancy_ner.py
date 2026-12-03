"""Verify that optional model spans follow vacancy roles through the parser."""

import importlib.util
import json
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from api.config import Settings
from api.services.documents import import_vacancies
from Parser.skill_evaluation import evaluate_uploads, reference_rows
from Parser.vacancy_input import VacancyParseError
from Parser.vacancy_ner import _partial_technical_name, _valid_surface, load_vacancy_skill_model
from Parser.vacancy_parser import parse_vacancy_text
from scorer.professional_expressions import ExpressionMention, canonical_skill_key
from tools.vacancy_ner_data import convert, mask_weak_annotations, overlay_reviewed_annotations


class FixtureSkillModel:
    revision = "test-model-revision"

    def find_many(self, lines):
        names = (r"Python|квантовой метрологии|фотонная метрология|оптической спектроскопии|"
                 r"спектральный анализ|логического завершения|сетей и протоколов|перебоев связи")
        return {
            line: [
                ExpressionMention(canonical_skill_key(m.group()), m.group(), "ner_skill", m.group(), *m.span())
                for m in re.finditer(names, line, re.I)
            ]
            for line in lines
        }


class VacancySkillModelTests(unittest.TestCase):
    def test_fragment_filter_preserves_full_technical_spelling(self):
        text = "Знание T-SQL и Node.js."
        self.assertTrue(_partial_technical_name(text, 7, 8))
        self.assertFalse(_partial_technical_name(text, 7, 12))
        self.assertFalse(_valid_surface("T"))
        self.assertTrue(_valid_surface("C++"))
        self.assertTrue(_valid_surface("Node.js"))
        self.assertTrue(_valid_surface("перегрузка операторов"))

    def test_merge_preserves_negation_and_scope(self):
        text = (
            "Инженер\nТребования: Python и квантовой метрологии.\n"
            "Фотонная метрология не требуется.\n"
            "Будет плюсом знание оптической спектроскопии.\n"
            "Наш стек: спектральный анализ.\nУсловия: Обучим фотонной метрологии."
        )
        baseline = parse_vacancy_text(text)
        parsed = parse_vacancy_text(text, ner_model=FixtureSkillModel())
        self.assertIn("Python", baseline.required_skills)
        self.assertEqual(parsed.required_skills, ["Python", "Квантовая метрология"])
        self.assertEqual(parsed.preferred_skills, ["Оптическая спектроскопия"])
        self.assertEqual(parsed.parse_details["ner_model_sha256"], FixtureSkillModel.revision)
        self.assertTrue(
            any(
                row["skill"] == "Фотонная метрология" and row["status"] == "not_required"
                for row in parsed.parse_details["skill_evidence"]
            )
        )
        self.assertEqual(
            parsed.parse_details["ner_context_candidates"],
            [
                {"text": "спектральный анализ", "section": "context"},
            ],
        )

    def test_ner_only_reports_model_mentions_and_uses_same_roles(self):
        text = "Инженер\nТребования: Python, PostgreSQL и знание квантовой метрологии."
        parsed = parse_vacancy_text(text, ner_model=FixtureSkillModel(), ner_only=True)
        self.assertEqual(parsed.required_skills, ["Python", "Квантовая метрология"])
        self.assertTrue(parsed.parse_details["ner_only"])
        with self.assertRaises(VacancyParseError):
            parse_vacancy_text(text, ner_only=True)

    def test_ner_candidate_that_describes_an_outcome_is_not_required(self):
        parsed = parse_vacancy_text(
            "Инженер\nТребования: Python. Доводите проверку до логического завершения.",
            ner_model=FixtureSkillModel(),
        )
        self.assertEqual(parsed.required_skills, ["Python"])
        self.assertEqual(parsed.parse_details["unconfirmed_skill_candidates"][0]["reason"], "dependent_outcome")

    def test_ner_coordinated_items_and_causal_objects_are_diagnostic(self):
        parsed = parse_vacancy_text(
            "Инженер\nТребования: Знание сетей и протоколов. "
            "Понимание причин перебоев связи и знание квантовой метрологии. Python.",
            ner_model=FixtureSkillModel(),
        )
        self.assertEqual(set(parsed.required_skills), {"Python", "Квантовая метрология"})
        self.assertEqual(
            {entry["reason"] for entry in parsed.parse_details["unconfirmed_skill_candidates"]},
            {"coordinated_expressions", "causal_context"},
        )

    def test_upload_metrics_count_required_and_preferred_separately(self):
        content = "Инженер\nТребования: Python. Будет плюсом знание оптической спектроскопии."
        refs, rows = reference_rows(
            {
                "gold.json": json.dumps(
                    {"required_skills": ["Python"], "preferred_skills": ["Оптическая спектроскопия"]}
                ).encode()
            }
        )
        report = evaluate_uploads(refs, rows, {"job.txt": content.encode()}, ner_model=FixtureSkillModel())
        self.assertEqual(report["micro_requirements"]["recall"], 1)
        self.assertEqual(report["micro_requirements"]["tp"], 2)

    def test_api_import_uses_model_setting(self):
        content = "Инженер\nТребования: Python и знание квантовой метрологии.".encode()
        data = {}

        class Store:
            def get_vacancy(self, key):
                return data.get(key)

            def upsert_vacancy(self, key, title, required_skills, description, details):
                data[key] = {"title": title, "required_skills": required_skills, "description": description, **details}

        errors = []
        with (
            patch("api.services.documents.get_settings", return_value=Settings(vacancy_ner_model_dir="model")),
            patch("api.services.documents.load_vacancy_skill_model", return_value=FixtureSkillModel()),
        ):
            result = import_vacancies(Store(), [("txt", content)], errors)
        self.assertEqual(errors, [])
        self.assertEqual(result[0]["required_skills"], ["Python", "Квантовая метрология"])

    def test_invalid_model_path_has_actionable_error(self):
        with self.assertRaisesRegex(VacancyParseError, "config.cfg"):
            load_vacancy_skill_model("missing/ner/fixture")

    @unittest.skipUnless(importlib.util.find_spec("spacy"), "spaCy is an optional dependency")
    def test_masked_proposals_are_unknown_instead_of_negative(self):
        import spacy
        from spacy.tokens import DocBin

        with TemporaryDirectory() as directory:
            root = Path(directory)
            split = root / "split.json"
            split.write_text(json.dumps({"train": ["train.pdf"], "validation": ["validation.pdf"]}), encoding="utf-8")
            raw, cleaned, docbin = (root / file for file in ("raw.jsonl", "reviewed.jsonl", "data.spacy"))
            row = {
                "document": "train.pdf", "text": "Python and Billing", "spans": [
                    {"text": "Python", "start": 0, "end": 6, "label": "SKILL", "source": "reference_surface"},
                    {"text": "Billing", "start": 11, "end": 18, "label": "SKILL", "source": "identifier_rule"},
                ]
            }
            raw.write_text(json.dumps(row) + "\n", encoding="utf-8")
            mask_weak_annotations(SimpleNamespace(split=split, annotations=raw, output=cleaned))
            convert(SimpleNamespace(annotations=cleaned, output=docbin))
            vocab = spacy.blank("ru").vocab
            doc, = DocBin().from_disk(docbin).get_docs(vocab)
            self.assertEqual([token.ent_iob_ for token in doc], ["B", "O", ""])
            row["document"] = "validation.pdf"
            raw.write_text(json.dumps(row) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "training documents"):
                mask_weak_annotations(SimpleNamespace(split=split, annotations=raw, output=cleaned))

    def test_manual_review_replaces_weak_labels_by_exact_source_line(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            split = root / "split.json"
            split.write_text(json.dumps({"train": ["job.pdf"], "validation": ["validation.pdf"]}), encoding="utf-8")
            original, reviewed, output = (root / file for file in ("base.jsonl", "reviewed.jsonl", "output.jsonl"))
            row = {"document": "job.pdf", "section": "requirements", "text": "Python and Billing", "spans": [{"text": "Billing"}]}
            other = {**row, "section": "context"}
            original.write_text("\n".join(map(json.dumps, (row, other))), encoding="utf-8")
            reviewed_row = {**row, "reviewed_role": "required", "spans": [{"text": "Python", "role": "required"}]}
            reviewed.write_text(json.dumps(reviewed_row), encoding="utf-8")
            args = SimpleNamespace(split=split, annotations=original, reviewed=reviewed, output=output)
            overlay_reviewed_annotations(args)
            self.assertEqual([json.loads(line) for line in output.read_text("utf-8").splitlines()], [reviewed_row, other])
            reviewed.write_text(json.dumps({**reviewed_row, "document": "validation.pdf"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "training documents"):
                overlay_reviewed_annotations(args)
