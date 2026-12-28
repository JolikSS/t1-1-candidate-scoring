"""Compatibility entry point; prefer python -m scorer.benchmark."""
from .benchmark import main, load, documents, run_dataset, select, OBJECTIVE

if __name__ == "__main__":
    main()
