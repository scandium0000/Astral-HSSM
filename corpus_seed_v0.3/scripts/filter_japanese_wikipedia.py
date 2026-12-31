#!/usr/bin/env python3
"""Entry point for wikipedia-ja; all outputs stay in quarantine."""
from collectors import cli_main

if __name__ == "__main__":
    raise SystemExit(cli_main('wikipedia-ja'))
