"""Scorer unit tests, including the three TF-IDF settings and legacy imports."""
import importlib.util
import unittest
from unittest.mock import patch
from sklearn.metrics.pairwise import cosine_similarity
from .preprocessing import ResidualAnalyzer, stop_set, Analyzer, LEMMA_PROFILE
from .config import CONFIGS, CONFIG_BY_NAME, DEFAULT_CONFIG
from .scorer import (fit_corpus_tfidf, score_fitted, calculate_corpus_similarities,
                     weighted_results, pure_results, PURE_RANKING_VERSION, rank_result_rows)

class ScorerRevisionTests(unittest.TestCase):
    def setUp(self):
        if not importlib.util.find_spec("simplemma"):
            patcher = patch('scorer.preprocessing.lemma', lambda word: word)
            patcher.start()
            self.addCleanup(patcher.stop)
        stop_set.cache_clear()
        self.addCleanup(stop_set.cache_clear)

    def test_duplicate_fields_and_literal_terms(self):
        vacancy = {"id": "v", "description": "Python, Postgres", "title": "Python",
                   "requirements": "Python, Postgres", "required_skills": ["Python", "PostgreSQL"]}
        resume = {"resume_id": "r", "anonymized_text": "Python, PostgreSQL", "skills": ["Python", "Postgres"]}
        fitted = fit_corpus_tfidf([resume], vacancy, [resume], [vacancy])
        self.assertEqual(len(fitted.documents), 2)
        for document, term in zip(fitted.documents, ("postgres", "postgresql")):
            features = fitted.vectorizer.analyzer(document)
            self.assertEqual(features, ["word:python", "word:" + term])

    def test_formula_zero_and_missing(self):
        vacancy = {"description": "Python, Docker"}
        resumes = [{"resume_id": "a", "anonymized_text": "Python"},
                   {"resume_id": "b", "anonymized_text": "cooking"},
                   {"resume_id": "c", "anonymized_text": ""}]
        fitted = fit_corpus_tfidf(resumes, vacancy, [], [])
        scores = calculate_corpus_similarities(resumes, vacancy, [], [])
        expected = cosine_similarity(fitted.matrix[fitted.candidate_indices], fitted.matrix[fitted.vacancy_index]).ravel()
        self.assertAlmostEqual(scores[0], 100 * expected[0])
        self.assertEqual(scores[1:], [0.0, None])

    def test_empty_vacancy(self):
        with self.assertRaises(ValueError):
            calculate_corpus_similarities([{"anonymized_text": "Python"}], {}, [], [])

    def test_negative_skill_not_reintroduced(self):
        vacancy = {"description": "Docker is not required. Python is required.", "required_skills": ["Docker", "Python"]}
        fitted = fit_corpus_tfidf([], vacancy, [], [])
        features = fitted.vectorizer.analyzer(fitted.documents[0])
        self.assertNotIn("word:docker", features)
        self.assertIn("word:python", features)

    def test_stable_ranking_and_no_coverage_effect(self):
        resumes = [{"resume_id": x, "skills": ["Python"] if x == "a" else []} for x in "abcd"]
        vacancy = {"required_skills": ["Python"], "critical_skills": ["Python"]}
        rows = pure_results(resumes, [12.12341, 12.12342, None, 12.12342], vacancy)
        self.assertEqual([r["resume_id"] for r in rows], ["b", "d", "a", "c"])
        self.assertEqual(rows[0]["score"], 12.12342)
        self.assertEqual(rows[-1]["status"], "insufficient_text")
        self.assertEqual(rows[0]["ranking_version"], PURE_RANKING_VERSION)

    def test_conflicting_ids(self):
        with self.assertRaises(ValueError):
            fit_corpus_tfidf([{"resume_id": "a", "anonymized_text": "Python"}], {"description": "Python"},
                             [{"resume_id": "a", "anonymized_text": "Docker"}], [])

class V7Tests(unittest.TestCase):
    def setUp(self):
        self.patcher = patch('scorer.preprocessing.lemma', lambda word: word)
        self.patcher.start()
        stop_set.cache_clear()
        self.addCleanup(self.patcher.stop)
        self.addCleanup(stop_set.cache_clear)

    def features(self, profile, text):
        config = CONFIG_BY_NAME[profile]
        return Analyzer(('Python', 'Docker', 'PostgreSQL', 'C++', 'C#', '.NET'), config)(text)

    def test_exact_profiles(self):
        self.assertEqual(list(CONFIG_BY_NAME), ['minimal', 'minimal-raw', 'minimal-min2'])
        self.assertEqual(DEFAULT_CONFIG.name, 'minimal')
        self.assertFalse(CONFIG_BY_NAME['minimal-raw'].sublinear_tf)
        self.assertEqual(CONFIG_BY_NAME['minimal-min2'].min_df, 2)

    def test_no_alias_expansion(self):
        for config in CONFIGS:
            self.assertEqual(self.features(config.name, 'Postgres'), ['word:postgres'])

    def test_negation_all(self):
        for config in CONFIGS:
            features = self.features(config.name, 'Docker is not required. Python is required.')
            self.assertFalse(any('docker' in f for f in features), config.name)
            self.assertTrue(any(f.endswith(':python') for f in features), config.name)

    def test_tokenization(self):
        features = ResidualAnalyzer('none', 'none')('C C++ C# .NET Node.js CI/CD учёт.')
        for token in ('c', 'c++', 'c#', '.net', 'node.js', 'ci/cd', 'учет'):
            self.assertIn('word:' + token, features)

    def test_no_stop_vs_minimal(self):
        self.assertIn('word:и', ResidualAnalyzer('none', 'none')('и не'))
        self.assertEqual(ResidualAnalyzer('none', 'minimal')('и не'), ['word:не'])

    def test_only_unigrams(self):
        for config in CONFIGS:
            self.assertEqual(self.features(config.name, 'Data systems'), ['word:data', 'word:systems'])

    def test_v6_minimal_token_equivalence(self):
        # The old residual analyzer generated bigrams and then discarded them.
        for text in ('C C++ C# .NET Node.js CI/CD учёт.', 'Data systems! 123 Python3.12',
                     'a-b;word. .NET\nPython', '2020 3.14 1234', '  '):
            previous = [f for f in ResidualAnalyzer('none', 'none')(text) if f.startswith('word:')]
            self.assertEqual(self.features('minimal', text), previous)

    def test_tf_settings_and_df(self):
        vacancy = {'description': 'Python Python Python Docker'}
        resumes = [{'anonymized_text': 'Python Docker unique'}, {'anonymized_text': 'Python'}]
        fits = [fit_corpus_tfidf(resumes, vacancy, [], [], config=c) for c in CONFIGS]
        self.assertTrue(fits[0].vectorizer.sublinear_tf)
        self.assertFalse(fits[1].vectorizer.sublinear_tf)
        self.assertIn('word:unique', fits[0].vectorizer.vocabulary_)
        self.assertNotIn('word:unique', fits[2].vectorizer.vocabulary_)
        self.assertNotEqual(score_fitted(fits[0], 0, fits[0].candidate_indices),
                            score_fitted(fits[1], 0, fits[1].candidate_indices))

    def test_formula_all(self):
        vacancy = {'description': 'Python data systems'}
        resumes = [{'resume_id': 'a', 'anonymized_text': 'Python data systems'},
                   {'resume_id': 'b', 'anonymized_text': 'cooking'}, {'resume_id': 'c', 'anonymized_text': ''}]
        for config in CONFIGS:
            fitted = fit_corpus_tfidf(resumes, vacancy, [{"anonymized_text": "cooking"}], [], config=config)
            scores = score_fitted(fitted, fitted.vacancy_index, fitted.candidate_indices)
            expected = cosine_similarity(fitted.matrix[fitted.candidate_indices], fitted.matrix[fitted.vacancy_index]).ravel()
            self.assertAlmostEqual(scores[0], expected[0]*100)
            self.assertEqual(scores[1:], [0., None])

    def test_default_equals_explicit(self):
        args = ([{'anonymized_text': 'Python data'}], {'description': 'Python data systems'}, [], [])
        self.assertEqual(calculate_corpus_similarities(*args), calculate_corpus_similarities(*args, config='minimal'))

    def test_weights_ignored(self):
        resumes = [{'resume_id': 'a', 'skills': ['Python']}, {'resume_id': 'b'}, {'resume_id': 'c'}]
        vacancy = {'required_skills': ['Python'], 'critical_skills': ['Python']}
        rows = weighted_results(resumes, [10., 20., None], vacancy, coverage_weight=.7, critical_multiplier=10.)
        self.assertEqual(rows, pure_results(resumes, [10., 20., None], vacancy))
        self.assertEqual([r['score'] for r in rows], [20., 10., None])
        self.assertEqual(rows[0]['ranking_version'], PURE_RANKING_VERSION)
        self.assertEqual(rank_result_rows([{'resume_id': 'a', 'score': 99., 'text_similarity': 1.}, {'resume_id': 'b', 'score': 0., 'text_similarity': 2.}])[0]['score'], 2.)

    def test_empty_vacancy(self):
        with self.assertRaises(ValueError):
            calculate_corpus_similarities([{'anonymized_text': 'Python'}], {}, [], [], config='minimal')


@unittest.skipUnless(importlib.util.find_spec('simplemma') and importlib.util.find_spec('pymorphy3'), 'Morphology dependencies unavailable')
class RussianTests(unittest.TestCase):
    def test_russian_lemma(self):
        a = ResidualAnalyzer('lemma', 'minimal')('системами')
        b = ResidualAnalyzer('lemma', 'minimal')('система')
        self.assertEqual(a, b)

    def test_russian_negation(self):
        for config in CONFIGS:
            analyzer = Analyzer(('Python', 'Docker'), config)
            features = analyzer('Не знаю Docker. Использую Python.')
            self.assertFalse(any('docker' in f for f in features), config.name)
            self.assertTrue(any('python' in f for f in features), config.name)

class CompatibilityTests(unittest.TestCase):
    def test_old_imports(self):
        from scorer.skill_matching import find_skill_mentions
        from scorer.professional_expressions import extract_skill_mentions
        from scorer.expression_catalog import DEFAULT_SKILLS
        from scorer.text_similarity import calculate_corpus_similarities as old_score
        from scorer.weighted_ranking import weighted_results as old_rank
        from scorer.benchmark import analyze_skills
        self.assertIn("Python", DEFAULT_SKILLS)
        self.assertEqual(find_skill_mentions("Python", ["Python"]), ["Python"])
        self.assertEqual(extract_skill_mentions("Python", ["Python"])[0].canonical, "python")
        self.assertIs(old_score, calculate_corpus_similarities)
        self.assertIs(old_rank, weighted_results)
        self.assertEqual(analyze_skills(["Python"], ["Python"])['score'], 100)


if __name__ == "__main__":
    unittest.main()
