"""Standalone benchmark of the selected Scorer v7 production configuration."""
import argparse
from collections import defaultdict
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from time import perf_counter
import traceback
import unittest

ROOT = Path(__file__).resolve().parent


def print_metrics(report):
    m = report["metrics"]
    k = m["k"]
    positives = m["queries"] - m["queries_without_positive_labels"]
    found = m["true_positive"]
    total = found + m["false_negative"]

    def row(title, key, description):
        value = m[key]
        result = f"{value:.2%}" if value is not None else "—"
        print(f"{title:<14} {result:>7}  {description}")

    print(f"Проверено сочетаний резюме и вакансий: {m['pairs']}")
    print(f"Обнаружено подходящих: {found} из {total} ({m['recall']:.2%})\n")
    row("Precision", "precision", "Доля подходящих среди отобранных")
    row("Recall", "recall", "Доля найденных среди всех подходящих")
    row("F1", "f1", "Баланс точности и полноты")
    row("ROC-AUC", "roc_auc", "Способность различать классы")
    depth = "первых пяти" if k == 5 else f"топ-{k}"

    noun = "вакансии" if positives % 10 == 1 and positives % 100 != 11 else "вакансиям"
    print(f"\nРанжирование по {positives} {noun} с подходящими резюме\n")
    row(f"Precision@{k}", "precision_at_k", f"Доля подходящих в топ-{k}")
    row("MAP", "map", "Качество ранжирования резюме")
    row(f"nDCG@{k}", "ndcg_at_k", f"Качество {depth} позиций")
    print(f"\nPrecision@{k} по всем вакансиям ({m['queries']})"
          f"  {m['precision_at_k_all_queries']:.2%}")
    if report["source"] == "synthetic":
        print("Синтетические данные · проверка работоспособности")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="Run using the current Python environment")
    parser.add_argument("--dataset", type=Path, default=ROOT / "datasets" / "benchmark.fit-en.json")
    parser.add_argument("--engine", type=Path, default=ROOT / "engine",
                        help="Directory containing compatible scorer/ and api/ packages")
    parser.add_argument("--split", choices=("train", "validation", "test"), default="test")
    parser.add_argument("--threshold", type=float, default=4.4648)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--input-mode", choices=("supplied", "legacy"), default="supplied")
    parser.add_argument("--output", type=Path, default=ROOT / "scorer-result-en.json")
    parser.add_argument("--unit-tests", action="store_true", help="Run the original scorer unit tests instead")
    args = parser.parse_args()
    if not 0 <= args.threshold <= 100 or args.k < 1:
        parser.error("Require threshold in 0..100 and k >= 1")

    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    engine = args.engine.resolve()
    sys.path.insert(0, str(engine))
    import scorer

    if not Path(scorer.__file__).resolve().is_relative_to(engine):
        raise RuntimeError("Scorer was imported from an unexpected directory.")
    if args.unit_tests:
        suite = unittest.defaultTestLoader.loadTestsFromName("scorer.test_scorer")
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        return 0 if result.wasSuccessful() and not result.skipped else 1

    from scorer.benchmark import load
    from scorer.config import DEFAULT_CONFIG
    from scorer.evaluation import (dataset_audit, prepare_evaluation, queries_from_fit,
                                   metrics as engine_metrics, diagnostics)

    def metrics(rows, *, threshold, k):
        values = engine_metrics(rows, threshold=threshold, k=k)
        # Older external engines expose only the all-vacancy mean here.
        if "precision_at_k_all_queries" not in values:
            values["precision_at_k_all_queries"] = values["precision_at_k"]
            values["precision_at_k"] = diagnostics(rows, k)["precision_at_k_positive_queries"]
        return values

    from scorer.preprocessing import runtime_versions
    from scorer.scorer import fit_prepared, PURE_RANKING_VERSION

    start = perf_counter()
    dataset, metadata = load(args.dataset.resolve())
    selected = [j for j in dataset.judgments if j.split == args.split]
    if not selected:
        raise ValueError(f"No labels in split {args.split}")
    if {j.label for j in selected} != {0, 1}:
        raise ValueError("Selected split must contain both positive and negative pairs.")
    context = prepare_evaluation(dataset, args.split,
                                 extract_resume_skills=args.input_mode == "legacy")
    after_prepare = perf_counter()
    fitted = fit_prepared(context[0], config=DEFAULT_CONFIG)
    queries = queries_from_fit(context, fitted)
    after_score = perf_counter()

    pairs = []
    for query in queries:
        rows = sorted(
            zip(query["resumes"], query["similarities"]),
            key=lambda row: (-(row[1] if row[1] is not None else -1), row[0]["resume_id"]),
        )
        for rank, (resume, score) in enumerate(rows, 1):
            rid = resume["resume_id"]
            label = query["labels"][rid]
            pairs.append({"vacancy_id": query["vacancy"]["id"], "resume_id": rid,
                          "domain": query["domain"], "rank": rank, "label": label,
                          "score": score,
                          "predicted_label": int(score is not None and score >= args.threshold)})
    values = metrics(pairs, threshold=args.threshold, k=args.k)
    by_domain = defaultdict(list)
    for pair in pairs:
        by_domain[pair["domain"]].append(pair)
    matrix = fitted.matrix
    report = {
        "scorer": "v7", "ranking_version": PURE_RANKING_VERSION,
        "formula": "100 * cosine_similarity(TF-IDF)",
        "configuration": asdict(DEFAULT_CONFIG), "runtime_versions": runtime_versions(),
        "code_sha256": {p.name: sha256(p.read_bytes()).hexdigest()
                        for p in sorted((engine / "scorer").glob("*.py"))},
        "dataset": metadata, "source": dataset.source,
        "audit": dataset_audit(dataset), "split": args.split,
        "input_mode": args.input_mode, "corpus_policy": "split",
        "metrics": values, "diagnostics": diagnostics(pairs, args.k),
        "by_domain": {name: metrics(rows, threshold=args.threshold, k=args.k)
                      for name, rows in sorted(by_domain.items())},
        "features": int(matrix.shape[1]), "matrix_nonzero": int(matrix.nnz),
        "matrix_bytes": int(matrix.data.nbytes + matrix.indices.nbytes + matrix.indptr.nbytes),
        "preparation_seconds": round(after_prepare - start, 3),
        "fit_and_score_seconds": round(after_score - after_prepare, 3),
        "elapsed_seconds": round(perf_counter() - start, 3),
        "results": pairs,
    }
    if args.dataset.resolve() == (ROOT / "datasets" / "benchmark.fit-en.json").resolve():
        report["protocol"] = {
            "source": "https://huggingface.co/datasets/cnamuangtoun/resume-job-description-fit",
            "selection": "Pooled train + test, English, development only",
            "labels": {"Good Fit": 1, "No Fit": 0, "Potential Fit": "excluded"},
            "duplicates": "grouped by stripped text, conflicting binary labels excluded",
        }
    output = args.output.resolve()
    temporary = output.with_name(output.name + ".tmp")
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                         encoding="utf-8")
    temporary.replace(output)
    print_metrics(report)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        log = ROOT / "scorer-error.txt"
        try:
            log.write_text(traceback.format_exc(), encoding="utf-8")
        except OSError:
            pass
        print(f"Benchmark failed: {error}\nDetails: {log}", file=sys.stderr)
        raise SystemExit(1)
