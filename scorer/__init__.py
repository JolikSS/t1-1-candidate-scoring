"""Candidate scoring; old module imports remain available during migration."""

import sys as _sys

from . import dictionary, preprocessing, scorer

# Explicit aliases for the former module paths. No duplicate implementations.
for _module, _names in (
    (dictionary, ("expression_catalog", "skill_catalog_extension", "competency_patterns", "calibration_gate")),
    (
        preprocessing,
        (
            "ablation",
            "lemmatization",
            "lexical_skill_matching",
            "professional_expressions",
            "spacy_skill_matching",
            "skill_matching",
            "experiments",
        ),
    ),
    (scorer, ("benchmark",)),
):
    for _name in _names:
        _sys.modules[f"{__name__}.{_name}"] = _module
        globals()[_name] = _module

del _module, _names, _name, _sys
