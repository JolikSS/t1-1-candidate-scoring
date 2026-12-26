"""Compare three minimal TF-IDF settings on development data; optional held-out test."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from .config import CONFIGS, CONFIG_BY_NAME
from .preprocessing import base_analyzer, runtime_versions, canonical_skill_key
from .scorer import fit_prepared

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


OBJECTIVE = ("ndcg_at_k", "map", "precision_at_k", "roc_auc")


def load(path):
    from .evaluation import BenchmarkDataset

    raw = path.read_bytes()
    return BenchmarkDataset.model_validate_json(raw), {
        "path": str(path), "sha256": hashlib.sha256(raw).hexdigest(),
    }


def documents(dataset, split):
    """Detect exact text reuse, including across different filenames and IDs."""
    labels = [j for j in dataset.judgments if j.split == split]
    if not labels:
        raise ValueError(f"No {split} judgments")
    vacancy_ids = {j.vacancy_id for j in labels}
    resume_ids = {j.resume_id for j in labels}
    def fingerprint(text):
        return hashlib.sha256(" ".join(text.casefold().split()).encode()).hexdigest()
    return ({("vacancy", fingerprint(v.description)) for v in dataset.vacancies if v.id in vacancy_ids}
            | {("resume", fingerprint(r.anonymized_text)) for r in dataset.resumes if r.resume_id in resume_ids})


def run_dataset(dataset, split, configs, *, threshold, k, cache_size=2048,
                input_mode="legacy", details=False, progress=False):
    from .evaluation import dataset_audit, metrics, prepare_evaluation, queries_from_fit, diagnostics

    start = perf_counter()
    if progress:
        print(f"[{split}] Preparing documents ({input_mode})", file=sys.stderr, flush=True)
    context = prepare_evaluation(dataset, split, extract_resume_skills=input_mode == "legacy")
    preparation_time = perf_counter() - start
    # All settings use exactly the same tokenizer. Cache it once if the
    # corpus fits within the requested document-cache limit.
    from .preprocessing import (lemma, stop_set, _cached_raw_mentions, _patterns,
                                token_key, parsed_word, alias_index)
    for fn in (lemma, stop_set, _cached_raw_mentions, _patterns, token_key, parsed_word, alias_index):
        fn.cache_clear()
    base = base_analyzer(context[0][1], cache_size=cache_size)
    feature_time = None
    if len(set(context[0][0])) <= cache_size:
        start = perf_counter()
        for i, document in enumerate(context[0][0], 1):
            base(document)
            if progress and i % 100 == 0:
                print(f"[{split}] Tokenizing {i}/{len(context[0][0])} documents", file=sys.stderr, flush=True)
        feature_time = perf_counter() - start
    results = []
    timings = []
    for config in configs:
        start = perf_counter()
        if progress:
            print(f"[{split}] {config.name}", file=sys.stderr, flush=True)
        timings.append({"config": config.name, "seconds": feature_time,
                        "shared": feature_time is not None})
        fit_start = perf_counter()
        try:
            fitted = fit_prepared(context[0], config=config, base=base)
            queries = queries_from_fit(context, fitted)
        except ValueError as exc:
            if not any(s in str(exc) for s in ("no TF-IDF features", "After pruning", "max_df corresponds")):
                raise
            results.append({"config": config.name, "error": str(exc)})
            continue
        fit_time = perf_counter() - fit_start
        pairs = [{"vacancy_id": q["vacancy"]["id"], "resume_id": r["resume_id"],
                  "label": q["labels"][r["resume_id"]], "score": score}
                 for q in queries for r, score in zip(q["resumes"], q["similarities"])]
        scores = [p["score"] for p in pairs if p["score"] is not None]
        extra = diagnostics(pairs, k)
        if not details:
            extra.pop("per_query")
        matrix = fitted.matrix
        results.append({"config": config.name, "metrics": metrics(pairs, threshold=threshold, k=k),
                        "diagnostics": extra, "features": int(matrix.shape[1]),
                        "matrix_nonzero": int(matrix.nnz),
                        "matrix_bytes": int(matrix.data.nbytes + matrix.indices.nbytes + matrix.indptr.nbytes),
                        "preprocessing_seconds": round(feature_time, 3) if feature_time is not None else None,
                        "fit_and_score_seconds": round(fit_time, 3),
                        "elapsed_seconds": round(perf_counter() - start + (feature_time or 0), 3),
                        "score_distribution": {"min": min(scores), "median": median(scores), "max": max(scores)} if scores else None})
        del fitted, matrix, queries, pairs
    base.cache_clear()
    return {"split": split, "audit": dataset_audit(dataset),
            "preparation_seconds": round(preparation_time, 3),
            "shared_feature_preparation_seconds": round(feature_time, 3) if feature_time is not None else None,
            "preprocessing_timings": timings, "input_mode": input_mode, "evaluations": results}


def select(results, configs):
    """Equal weight per validation dataset, not per pair or number of documents."""
    table = []
    for config in configs:
        rows = [next(r for r in d["evaluations"] if r["config"] == config.name) for d in results]
        if any("error" in row for row in rows):
            continue
        summary = {key: mean(row["metrics"][key] for row in rows)
                   if all(row["metrics"][key] is not None for row in rows) else None
                   for key in OBJECTIVE}
        if summary["ndcg_at_k"] is not None and summary["map"] is not None:
            table.append({"config": config.name, **summary})
    if not table:
        raise ValueError("No valid configurations on all validation datasets")
    # Stable tie: order of the predeclared configurations.
    table.sort(key=lambda r: tuple(-(r[key] if r[key] is not None else -1) for key in OBJECTIVE))
    return table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("datasets", type=Path, nargs="*", help="Benchmark JSON files; validation split used for tuning")
    parser.add_argument("--test", type=Path, action="append", default=[], help="Independent benchmark JSON with test split; repeatable")
    parser.add_argument("--development", type=Path, action="append", default=[],
                        help="Previously inspected test split, explicitly reused for development (not independent)")
    parser.add_argument("--grid", choices=("all", "v7"), default="v7")
    parser.add_argument("--input-mode", choices=("legacy", "supplied"), default="supplied",
                        help="Legacy re-extracts resume skills; supplied uses only input fields and the shared analyzer")
    parser.add_argument("--details", action="store_true", help="Include per-query statistics, no document texts")
    parser.add_argument("--quiet", action="store_true", help="Suppress progress on stderr")
    parser.add_argument("--config", choices=CONFIG_BY_NAME, action="append", help="Limit grid; repeatable")
    parser.add_argument("--threshold", type=float, default=10)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--cache-size", type=int, default=2048)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.k < 1 or not 0 <= args.threshold <= 100 or args.cache_size < 0:
        parser.error("Require k >= 1, threshold in 0..100 and cache-size >= 0")
    configs = tuple(CONFIG_BY_NAME[name] for name in dict.fromkeys(args.config)) if args.config else CONFIGS
    if not args.datasets and not args.development:
        parser.error("Supply a validation dataset or --development PATH for a previously inspected test split")
    validation = [(dataset, meta, "validation") for dataset, meta in map(load, args.datasets)]
    validation += [(dataset, meta, "test") for dataset, meta in map(load, args.development)]
    tests = [(dataset, meta, "test") for dataset, meta in map(load, args.test)]
    if len({(meta["sha256"], split) for _, meta, split in validation}) != len(validation):
        parser.error("Duplicate validation datasets")
    val_docs = set()
    for dataset, _, split in validation:
        val_docs.update(documents(dataset, split))
        if {j.label for j in dataset.judgments if j.split == split} != {0, 1}:
            parser.error("Each validation dataset needs both classes")
    for dataset, _, split in tests:
        if val_docs & documents(dataset, split):
            parser.error("Validation and test contain identical document text; use independent documents")
    def run(items, choices):
        return [{**meta, **run_dataset(dataset, split, choices, threshold=args.threshold,
                                       k=args.k, cache_size=args.cache_size, input_mode=args.input_mode,
                                       details=args.details, progress=not args.quiet)} for dataset, meta, split in items]
    results = run(validation, configs)
    leaderboard = select(results, configs)
    winner = CONFIG_BY_NAME[leaderboard[0]["config"]]
    report = {"experiment_version": "scorer-v7-minimal", "runtime_versions": runtime_versions(),
              "formula": "100 * cosine_similarity(TF-IDF)", "corpus_policy": "split",
              "selection_objective": list(OBJECTIVE), "dataset_aggregation": "equal dataset mean",
              "threshold": args.threshold, "k": args.k, "input_mode": args.input_mode,
              "development_reuses_test_split": bool(args.development), "configurations": [asdict(c) for c in configs],
              "validation": results, "leaderboard": leaderboard, "selected": asdict(winner),
              "timing_note": "Tokenization is shared when all unique documents fit the cache. elapsed_seconds includes the shared preprocessing time for each profile as a standalone estimate; do not sum it across profiles. Otherwise fit_and_score_seconds includes on-demand tokenization and cache effects. matrix_bytes counts CSR storage only.",
              "test": run(tests, (winner,)) if tests else []}
    output = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
