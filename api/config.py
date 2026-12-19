"""Validated environment settings shared by the API and launcher."""

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


class Settings(BaseModel):
    max_documents: int = Field(default=500, ge=1, le=500)
    max_document_bytes: int = Field(default=20 * 1024 * 1024, ge=1)
    max_batch_bytes: int = Field(default=512 * 1024 * 1024, ge=1)
    max_text_bytes: int = Field(default=2 * 1024 * 1024, ge=1, le=2 * 1024 * 1024)
    max_parallel_scores: int = Field(default=1, ge=1, le=32)
    coverage_weight: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    critical_multiplier: float = Field(default=2.0, gt=1, le=100, allow_inf_nan=False)
    neo4j_enabled: bool = False
    export_json: bool = False
    vacancy_ner_model_dir: Path | None = None


@lru_cache
def get_settings() -> Settings:
    mapping = {
        "max_documents": "MAX_BATCH_DOCUMENTS",
        "max_document_bytes": "MAX_DOCUMENT_BYTES",
        "max_batch_bytes": "MAX_BATCH_BYTES",
        "max_text_bytes": "MAX_TEXT_BYTES",
        "max_parallel_scores": "MAX_PARALLEL_SCORES",
        "coverage_weight": "SCORING_COVERAGE_WEIGHT",
        "critical_multiplier": "SCORING_CRITICAL_MULTIPLIER",
        "neo4j_enabled": "NEO4J_ENABLED",
        "export_json": "EXPORT_ANONYMIZED_JSON",
        "vacancy_ner_model_dir": "VACANCY_NER_MODEL_DIR",
    }
    raw = {key: os.environ[name] for key, name in mapping.items() if name in os.environ}
    # Приводим строки из .env к правильным типам перед валидацией Pydantic.
    typed: dict[str, object] = {}
    for key, value in raw.items():
        if key in {"neo4j_enabled", "export_json"}:
            typed[key] = value.strip().lower() in {"1", "true", "yes", "on"}
        elif key in {
            "max_documents",
            "max_document_bytes",
            "max_batch_bytes",
            "max_text_bytes",
            "max_parallel_scores",
        }:
            typed[key] = int(value)
        elif key in {"coverage_weight", "critical_multiplier"}:
            typed[key] = float(value)
        elif key == "vacancy_ner_model_dir":
            typed[key] = Path(value)
        else:
            typed[key] = value
    return Settings(**typed)
