#!/usr/bin/env python3
"""Run the repository's evidence-aware Maigret social adapter."""

from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY_ROOT))

from maigret.social import run  # noqa: E402

if __name__ == "__main__":
    run()
