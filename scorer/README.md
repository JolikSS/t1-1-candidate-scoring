# Scorer v7.1 — production

Single algorithm: word unigrams, TF-IDF (`min_df=1`, `max_df=1.0`, `sublinear_tf=True`, smooth IDF, L2 normalization), cosine similarity × 100. No neural networks in Scorer. Coverage is diagnostic only. The tokenizer and vectorization of v7.1 Final are unchanged. Empty vectors receive a null score and sort last; a vacancy without features is rejected. Legacy imports remain available for Parser compatibility.

Production files: `__init__.py`, `config.py`, `dictionary.py`, `preprocessing.py`, `scorer.py`. Evaluation is kept in `tools/`, not in the Scorer package. Existing project tests remain in `tests/`.

```sh
python -m tools.scoring_benchmark --development ~/Datasets/benchmark.fit.json --output ~/Datasets/scorer-results.json
python -m unittest discover -s tests -v
```

The latter includes legacy expectations for removed ranking and feature algorithms; see integration notes. The score is a lexical similarity, not a probability of suitability.
