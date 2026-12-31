#!/usr/bin/env python3
"""Entry point for react-zh-docs (use --source react-ja-docs for Japanese); quarantine only."""
from collectors import cli_main

if __name__ == "__main__":
    raise SystemExit(cli_main('react-zh-docs'))
