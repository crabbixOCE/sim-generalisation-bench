"""Compatibility entry point for the archived BoxingGym severity sweep."""
from experiments.boxinggym.upstream import *  # noqa: F403
from experiments.boxinggym.upstream import main


if __name__ == "__main__":
    raise SystemExit(main())
