#!/usr/bin/env python
"""Fail-closed replacement for the unsafe legacy production fix script."""

import sys


def main():
    print(
        "Disabled: this script previously published unverified records, "
        "extended deadlines, and marked sources verified without evidence. "
        "No database changes were made. Use the read-only "
        "'python manage.py diagnose_scholarships' command instead.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
