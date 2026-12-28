"""One text analyzer; only TF and document-frequency settings vary."""
from dataclasses import dataclass


@dataclass(frozen=True)
class TfidfConfig:
    name: str
    min_df: int = 1
    max_df: float = 1.0
    sublinear_tf: bool = True


DEFAULT_CONFIG = TfidfConfig('minimal')
CONFIGS = (
    DEFAULT_CONFIG,
    TfidfConfig('minimal-raw', sublinear_tf=False),
    TfidfConfig('minimal-min2', min_df=2),
)
CONFIG_BY_NAME = {config.name: config for config in CONFIGS}
