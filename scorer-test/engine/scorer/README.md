# Scorer v7

One production algorithm: the v6 `minimal` token stream and TF-IDF cosine similarity × 100. No neural models, coverage weights, critical multipliers or new dependencies. Only three TF-IDF settings remain, sharing the same features.

| Setting | TF | min_df |
|---|---|---|
| `minimal` (production default) | 1 + ln(tf) | 1 |
| `minimal-raw` | tf | 1 |
| `minimal-min2` | 1 + ln(tf) | 2 |

All settings use shared corpus IDF, smooth IDF, L2 normalization and max_df=1.0. Tokens preserve C++, C#, .NET and similar names, fold case and ё/е, omit standalone decimal integers, keep stop words and original word forms. Only known negated skill mentions are removed; positive words are not expanded or canonicalized into scoring features. Structured fields are merged without artificial repetition, and the existing dictionary still helps deduplicate skills and handle negation. Legacy lexical extraction and morphology utilities are retained for Parser compatibility; the primary residual-text analyzer does not lemmatize or generate bigrams or character grams. Negation detection is rule-based and is not a complete semantic interpretation of a document.

## Run

From the project root and its existing virtual environment, back up the old `scorer` directory and replace it rather than extracting over it.

```sh
python -m unittest scorer.test_scorer -v
python -m scorer.benchmark \
  --development ~/Datasets/benchmark.fit.json \
  --cache-size 4096 \
  --output ~/Datasets/scorer-v7-en.json
```

The benchmark checks the three settings; it does not change the production default. To run only `minimal`, add `--config minimal`. Positional datasets use their validation splits, `--development` reuses a known test split for tuning, and `--test` is for an independent dataset. The existing `python -m scorer.tune` entry point remains available. `--threshold` is only for diagnostic classification metrics; a cosine score is not a probability of job suitability. Ranking is by unrounded score; stable ID breaks ties. Empty resume vectors have no numeric score and sort last; a vacancy without features is an error (including after DF pruning).

The benchmark tokenizes once when the corpus fits the document-cache limit. `shared_feature_preparation_seconds` is the actual common preprocessing time; each `elapsed_seconds` includes it as a standalone estimate, so these numbers must not be summed. If the corpus is larger than the cache, tokenization happens during fit and timing can include cache effects. `matrix_bytes` measures CSR storage, not peak RAM.

## Files

- `config.py`: TF-IDF settings.
- `preprocessing.py`: unigram tokenizer, negation detection and compatibility extraction functions.
- `dictionary.py`: professional vocabulary and legacy rules used by extraction.
- `scorer.py`: shared corpus, similarity and ranking.
- `evaluation.py`, `benchmark.py`: metrics and CLI.
- `test_scorer.py`: unit tests.
- `__init__.py`, `tune.py`, `diagnostics.py`: old import paths and entry points.

## Validation and compatibility

Based on v6 Compact and the subsequent preprocessing.py patch. The v6 Minimal token stream, matrix and scores match v7 Minimal exactly on the small control corpus tested. The benchmark was smoke-tested with substitute API schemas, with and without caching. Local unit tests: 19 passed, 2 skipped because real Russian morphology dependencies (`pymorphy3` and `simplemma`) are unavailable. Full project tests and real corpus benchmark were not available here. The old module aliases and weighted_results signature are retained; weighted_results always uses pure cosine. Legacy skill-list coverage helpers still report coverage for diagnostics and must not be used as the final ranking score. The old profile names accepted by compatibility functions no longer select experimental text analyzers. Tools reading removed physical modules or old profile settings may need adjustment. The original task's benchmark evidence requirements are not automatically met by reusing the English data; independent evaluation and Russian language quality still need confirmation. Do not treat the output as an automatic hiring decision.
