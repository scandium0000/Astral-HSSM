#!/usr/bin/env python3
"""Entry point for fineweb2-ja (override with --source); all outputs stay in quarantine."""
from collectors import cli_main

if __name__ == "__main__":
    raise SystemExit(cli_main('fineweb2-ja'))
