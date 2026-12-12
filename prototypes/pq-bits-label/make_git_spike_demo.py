#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Mohamed Al-Qahiri and contributors
# SPDX-License-Identifier: Apache-2.0
"""Build the deterministic synthetic repository used by the Git spike demo."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

import pqbits_git_spike as spike


IDENTITY_ENV = {
    "GIT_AUTHOR_NAME": "PQ-Bits Demo",
    "GIT_AUTHOR_EMAIL": "demo@example.invalid",
    "GIT_COMMITTER_NAME": "PQ-Bits Demo",
    "GIT_COMMITTER_EMAIL": "demo@example.invalid",
}


def git(repo: Path, *args: str, authored_at: str | None = None) -> str:
    environment = os.environ.copy()
    environment.update(IDENTITY_ENV)
    if authored_at:
        environment["GIT_AUTHOR_DATE"] = authored_at
        environment["GIT_COMMITTER_DATE"] = authored_at
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
        env=environment,
    )
    return result.stdout.strip()


def build(output: Path, force: bool = False) -> dict:
    with tempfile.TemporaryDirectory(prefix="pqbits-demo-build-") as temporary:
        repo = Path(temporary) / "pqbits-demo"
        repo.mkdir()
        git(repo, "init", "-q")

        (repo / "calc.py").write_text("def answer():\n    return 1\n", encoding="utf-8")
        (repo / "check.py").write_text(
            "from calc import answer\nraise SystemExit(0 if answer() == 2 else 1)\n",
            encoding="utf-8",
        )
        (repo / "requirements.txt").write_text(
            "# Synthetic fixture; no third-party dependencies.\n", encoding="utf-8"
        )
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "base", authored_at="2026-12-11T00:00:00+00:00")
        base = git(repo, "rev-parse", "HEAD")

        (repo / "calc.py").write_text("def answer():\n    return 2\n", encoding="utf-8")
        git(repo, "add", "calc.py")
        git(repo, "commit", "-qm", "candidate", authored_at="2026-12-11T00:01:00+00:00")
        target = git(repo, "rev-parse", "HEAD")

        (repo / "calc.py").write_text("def answer():\n    return 1\n", encoding="utf-8")
        git(repo, "add", "calc.py")
        git(repo, "commit", "-qm", "held-out removal", authored_at="2026-12-11T00:02:00+00:00")
        heldout = git(repo, "rev-parse", "HEAD")

        claims = Path(temporary) / "claims.json"
        claims.write_text(json.dumps({
            "declared_sources": [{
                "repository": "local",
                "ref": base,
                "relationship": "declared baseline",
            }],
            "candidate_contribution": {
                "description": "Synthetic one-line functional change.",
                "paths": ["calc.py"],
            },
        }, indent=2) + "\n", encoding="utf-8")

        record = spike.analyze(
            repo,
            base,
            target,
            heldout,
            claims,
            "python3 check.py",
            True,
            30,
        )
        spike._write_outputs(record, output, force)
        (output / "claims.json").write_text(claims.read_text(encoding="utf-8"), encoding="utf-8")
        return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("examples/software-spike"))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    try:
        record = build(args.out, args.force)
    except (spike.SpikeError, subprocess.CalledProcessError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps({
        "output": str(args.out),
        "digest": record["integrity"]["digest"],
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
