#!/usr/bin/env python3
"""Refuse generated data in the git tree.

Issue #175: 22,277 scraped job files under temp/data were committed, so a clone was
about 80 MB of data around a 2 MB product. The app writes those files on every search
(config.RAW_DATA_PATH and config.PROCESSED_DATA_PATH), so they come back unless
something stops them. This script is that something. It runs in pre-commit on the
staged files and in CI on the whole tree (.github/workflows/repo-hygiene.yml).

Usage:
    python scripts/check_repo_hygiene.py            # every tracked file (CI)
    python scripts/check_repo_hygiene.py FILE ...   # only these files (pre-commit)

Exit code 0 when clean, 1 with one line per problem otherwise. Standard library only.
"""

from __future__ import annotations

import fnmatch
import os
import subprocess
import sys
from pathlib import PurePosixPath

# Paths the app or a developer generates. Never source.
FORBIDDEN_PATTERNS = (
    "temp/*",  # staging files and resumes, at the root or under jobhunter/
    "*/temp/*",
    "*/data/raw/*",
    "*/data/processed/*",
    "data/raw/*",
    "data/processed/*",
    "*.db",
    "*.sqlite",
    "*.sqlite3",
    ".env",
)

# Largest tracked file on 2026-11-30 is poetry.lock at 250 KB.
MAX_FILE_BYTES = 1_000_000
# Issue #175 asks for a clone under 5 MB of working files; the tree was 2.1 MB.
MAX_TREE_BYTES = 5_000_000


def forbidden(path: str) -> bool:
    """True when the path is generated data that must not be committed."""
    posix = PurePosixPath(path).as_posix()
    if posix == ".env.example":
        return False
    return any(fnmatch.fnmatch(posix, pattern) for pattern in FORBIDDEN_PATTERNS)


def find_problems(
    paths: list[str],
    sizes: dict[str, int],
    check_total: bool,
) -> list[str]:
    """Return a human-readable line for each rule a set of files breaks."""
    problems = []
    for path in paths:
        if forbidden(path):
            problems.append(f"{path}: generated data; it is in .gitignore for a reason")
        size = sizes.get(path, 0)
        if size > MAX_FILE_BYTES:
            problems.append(
                f"{path}: {size:,} bytes is over the {MAX_FILE_BYTES:,} byte limit per file"
            )
    if check_total:
        total = sum(sizes.get(p, 0) for p in paths)
        if total > MAX_TREE_BYTES:
            problems.append(
                f"tracked files total {total:,} bytes, over the {MAX_TREE_BYTES:,} byte budget"
            )
    return problems


def tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-z"], check=True, capture_output=True
    ).stdout
    return [p for p in out.decode().split("\0") if p]


def main(argv: list[str]) -> int:
    whole_tree = not argv
    paths = tracked_files() if whole_tree else argv
    # A path git still tracks may be deleted in the working tree; it weighs nothing.
    sizes = {p: os.path.getsize(p) for p in paths if os.path.isfile(p)}
    problems = find_problems(paths, sizes, check_total=whole_tree)
    for line in problems:
        print(line, file=sys.stderr)
    if problems:
        print(
            f"\n{len(problems)} problem(s). Unstage generated files with "
            "`git rm -r --cached <path>`; see CONTRIBUTING.md, 'Keep data out of git'.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
