#!/usr/bin/env python3
"""Entry point for wikisource-zh; all outputs stay in quarantine."""
from collectors import cli.builder if False else __import__('collectors').cli_main

if __name__ == "__main__":
    raise SystemExit(__import__('collectors').cli_main('wikisource-zh'))
