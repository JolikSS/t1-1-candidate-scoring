"""The single production TF-IDF configuration."""
from dataclasses import dataclass


@dataclass(frozen=True)
class TfidfConfig:
    name: str
    min_df: int = 1
    max_df: float = 1.0
    sublinear_tf: bool = True


DEFAULT_CONFIG = TfidfConfig('minimal')
# Retain the public names for existing callers.
CONFIGS = (DEFAULT_CONFIG,)
CONFIG_BY_NAME = {DEFAULT_CONFIG.name: DEFAULT_CONFIG}
