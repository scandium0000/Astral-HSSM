#!/usr/bin/env python3
"""Entry point for chinese-wikibooks-dump; all outputs stay in quarantine."""
from collectors import cli_main

if __name__ == "__main__":
    raise SystemExit(cli_main('chinese-wikibooks-dump'))
