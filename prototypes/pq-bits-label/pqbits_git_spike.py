#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Mohamed Al-Qahiri and contributors
# SPDX-License-Identifier: Apache-2.0
"""Deterministic Git evidence spike for bounded PQ-Bits provenance review.

This tool records evidence. It does not infer originality, authorship, fair
credit, legal ownership, or financial entitlement.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import io
import json
import shlex
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any


VERSION = "0.1.0"
SCHEMA_VERSION = "pqbits-software-spike-0.1"
MANIFEST_NAMES = {
    "Cargo.lock", "Cargo.toml", "composer.json", "composer.lock", "go.mod",
    "go.sum", "package-lock.json", "package.json", "pnpm-lock.yaml",
    "poetry.lock", "pom.xml", "pyproject.toml", "Pipfile", "Pipfile.lock",
    "uv.lock", "yarn.lock", "build.gradle", "build.gradle.kts",
}
MANIFEST_PATTERNS = ("requirements*.txt",)


class SpikeError(Exception):
    """A bounded, user-facing spike error."""


def _run(
    argv: list[str], *, cwd: Path, check: bool = True, text: bool = True,
    timeout: int | None = None,
) -> subprocess.CompletedProcess:
    try:
        result = subprocess.run(
            argv,
            cwd=cwd,
            check=False,
            capture_output=True,
            text=text,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise SpikeError(f"Command not found: {argv[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise SpikeError(f"Command timed out: {argv[0]}") from exc
    if check and result.returncode != 0:
        stderr = result.stderr if text else result.stderr.decode("utf-8", "replace")
        raise SpikeError(f"Command failed ({result.returncode}): {' '.join(argv)}\n{stderr.strip()}")
    return result


def _git(repo: Path, *args: str, check: bool = True, text: bool = True) -> subprocess.CompletedProcess:
    return _run(["git", *args], cwd=repo, check=check, text=text)


def _resolve_commit(repo: Path, ref: str) -> str:
    value = _git(repo, "rev-parse", "--verify", f"{ref}^{{commit}}").stdout.strip()
    if len(value) != 40:
        raise SpikeError(f"Unexpected commit identifier for {ref!r}")
    return value


def _commit_info(repo: Path, ref: str) -> dict[str, Any]:
    commit = _resolve_commit(repo, ref)
    tree = _git(repo, "rev-parse", f"{commit}^{{tree}}").stdout.strip()
    raw = _git(repo, "show", "-s", "--format=%an%x00%aI%x00%s", commit).stdout.rstrip("\n")
    author, authored_at, subject = (raw.split("\x00", 2) + ["", "", ""])[:3]
    return {
        "requested_ref": ref,
        "commit": commit,
        "tree": tree,
        "author_declared_in_git": author,
        "authored_at_declared_in_git": authored_at,
        "subject": subject,
    }


def _origin(repo: Path) -> str | None:
    result = _git(repo, "config", "--get", "remote.origin.url", check=False)
    return result.stdout.strip() or None


def _list_files(repo: Path, commit: str) -> list[str]:
    raw = _git(repo, "ls-tree", "-r", "--name-only", "-z", commit, text=False).stdout
    return [part.decode("utf-8", "replace") for part in raw.split(b"\0") if part]


def _blob(repo: Path, commit: str, path: str) -> bytes:
    return _git(repo, "show", f"{commit}:{path}", text=False).stdout


def _blob_evidence(repo: Path, commit: str | None, path: str | None) -> dict[str, Any] | None:
    if not commit or not path:
        return None
    data = _blob(repo, commit, path)
    return {
        "path": path,
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def _changed_files(repo: Path, base: str, target: str) -> list[dict[str, Any]]:
    raw = _git(repo, "diff", "--name-status", "-M", "-z", base, target, text=False).stdout
    fields = [part for part in raw.split(b"\0") if part]
    changes: list[dict[str, Any]] = []
    index = 0
    while index < len(fields):
        status = fields[index].decode("utf-8", "replace")
        index += 1
        kind = status[:1]
        if kind in {"R", "C"}:
            if index + 1 >= len(fields):
                raise SpikeError("Malformed Git rename/copy diff")
            before = fields[index].decode("utf-8", "replace")
            after = fields[index + 1].decode("utf-8", "replace")
            index += 2
        else:
            if index >= len(fields):
                raise SpikeError("Malformed Git name-status diff")
            path = fields[index].decode("utf-8", "replace")
            index += 1
            before = None if kind == "A" else path
            after = None if kind == "D" else path
        changes.append({
            "status": status,
            "before": _blob_evidence(repo, base, before),
            "after": _blob_evidence(repo, target, after),
        })
    return changes


def _is_manifest(path: str) -> bool:
    name = Path(path).name
    return name in MANIFEST_NAMES or any(fnmatch.fnmatch(name, pattern) for pattern in MANIFEST_PATTERNS)


def _manifest_evidence(repo: Path, commit: str) -> list[dict[str, Any]]:
    return [
        _blob_evidence(repo, commit, path)
        for path in _list_files(repo, commit)
        if _is_manifest(path)
    ]


def _archive_commit(repo: Path, commit: str, destination: Path) -> None:
    archive = _git(repo, "archive", "--format=tar", commit, text=False).stdout
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as bundle:
        try:
            bundle.extractall(destination, filter="data")
        except TypeError:  # pragma: no cover - fallback for older Python
            root = destination.resolve()
            for member in bundle.getmembers():
                member_path = (destination / member.name).resolve()
                if root != member_path and root not in member_path.parents:
                    raise SpikeError(f"Unsafe archive path: {member.name}")
                if member.issym():
                    link_path = (member_path.parent / member.linkname).resolve()
                    if root != link_path and root not in link_path.parents:
                        raise SpikeError(f"Unsafe archive link: {member.name}")
                elif member.islnk():
                    link_path = (destination / member.linkname).resolve()
                    if root != link_path and root not in link_path.parents:
                        raise SpikeError(f"Unsafe archive link: {member.name}")
            bundle.extractall(destination)


def _bounded_text(value: str, limit: int = 4000) -> str:
    if len(value) <= limit:
        return value
    return value[-limit:]


def _run_test(repo: Path, commit: str, command: str, timeout: int) -> dict[str, Any]:
    argv = shlex.split(command)
    if not argv:
        raise SpikeError("Test command is empty")
    with tempfile.TemporaryDirectory(prefix="pqbits-spike-") as temporary:
        snapshot = Path(temporary)
        _archive_commit(repo, commit, snapshot)
        try:
            result = _run(argv, cwd=snapshot, check=False, timeout=timeout)
            return {
                "status": "passed" if result.returncode == 0 else "failed",
                "return_code": result.returncode,
                "argv": argv,
                "stdout_tail": _bounded_text(result.stdout),
                "stderr_tail": _bounded_text(result.stderr),
            }
        except SpikeError as exc:
            if "timed out" not in str(exc):
                raise
            return {
                "status": "timeout",
                "return_code": None,
                "argv": argv,
                "stdout_tail": "",
                "stderr_tail": str(exc),
            }


def _load_claims(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SpikeError(f"Cannot read claims file: {exc}") from exc
    if not isinstance(value, dict):
        raise SpikeError("Claims file must contain a JSON object")
    return value


def _source_status(repo: Path, claims: dict[str, Any]) -> dict[str, Any]:
    sources = claims.get("declared_sources", [])
    if not sources:
        return {"status": "not_declared", "sources": []}
    if not isinstance(sources, list) or not all(isinstance(item, dict) for item in sources):
        raise SpikeError("declared_sources must be an array of objects")
    checked = []
    for source in sources:
        item = dict(source)
        ref = item.get("ref")
        repository = item.get("repository", "local")
        if repository not in {"local", None}:
            item["local_resolution"] = "external_not_resolved"
        elif not isinstance(ref, str) or not ref:
            item["local_resolution"] = "missing_ref"
        else:
            result = _git(repo, "rev-parse", "--verify", f"{ref}^{{commit}}", check=False)
            if result.returncode == 0:
                item["local_resolution"] = "resolved"
                item["resolved_commit"] = result.stdout.strip()
            else:
                item["local_resolution"] = "unresolved"
        checked.append(item)
    statuses = {item["local_resolution"] for item in checked}
    overall = "supported_local_refs" if statuses == {"resolved"} else "partially_or_not_resolved"
    return {"status": overall, "sources": checked}


def _functional_delta(tests: dict[str, Any]) -> str:
    base = tests.get("base", {}).get("status")
    target = tests.get("target", {}).get("status")
    if not base or not target:
        return "not_evaluated"
    if base != "passed" and target == "passed":
        return "gain_observed_in_test_scope"
    if base == "passed" and target != "passed":
        return "degradation_observed_in_test_scope"
    if base == target == "passed":
        return "no_pass_fail_change_both_passed"
    return "no_pass_fail_change_both_not_passing"


def _heldout_status(tests: dict[str, Any]) -> str:
    target = tests.get("target", {}).get("status")
    heldout = tests.get("heldout", {}).get("status")
    if heldout is None:
        return "not_evaluated"
    if target == "passed" and heldout != "passed":
        return "supported_within_test_scope"
    if target == "passed" and heldout == "passed":
        return "not_supported_by_test"
    return "inconclusive_target_not_passing"


def _canonical_digest(record: dict[str, Any]) -> str:
    data = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def analyze(
    repo: Path, base_ref: str, target_ref: str, heldout_ref: str | None,
    claims_path: Path | None, test_command: str | None, allow_test_execution: bool,
    timeout: int,
) -> dict[str, Any]:
    repo = repo.resolve()
    if not repo.is_dir():
        raise SpikeError(f"Repository directory does not exist: {repo}")
    if _git(repo, "rev-parse", "--is-inside-work-tree", check=False).stdout.strip() != "true":
        raise SpikeError(f"Not a Git work tree: {repo}")
    if test_command and not allow_test_execution:
        raise SpikeError("Refusing to execute repository code without --allow-test-execution")

    base = _commit_info(repo, base_ref)
    target = _commit_info(repo, target_ref)
    heldout = _commit_info(repo, heldout_ref) if heldout_ref else None
    claims = _load_claims(claims_path)
    source_evidence = _source_status(repo, claims)
    changes = _changed_files(repo, base["commit"], target["commit"])

    base_files = set(_list_files(repo, base["commit"]))
    target_files = set(_list_files(repo, target["commit"]))
    changed_target_paths = {
        change["after"]["path"] for change in changes if change["after"] is not None
    }
    candidate = claims.get("candidate_contribution", {})
    candidate_paths = candidate.get("paths", []) if isinstance(candidate, dict) else []
    if not isinstance(candidate_paths, list) or not all(isinstance(path, str) for path in candidate_paths):
        raise SpikeError("candidate_contribution.paths must be an array of strings")

    tests: dict[str, Any] = {}
    if test_command:
        tests["base"] = _run_test(repo, base["commit"], test_command, timeout)
        tests["target"] = _run_test(repo, target["commit"], test_command, timeout)
        if heldout:
            tests["heldout"] = _run_test(repo, heldout["commit"], test_command, timeout)

    heldout_effect = _heldout_status(tests)
    functional_delta = _functional_delta(tests)
    if heldout_effect == "supported_within_test_scope":
        retained = "retained_effect_supported_within_test_scope"
    elif heldout_effect == "not_supported_by_test":
        retained = "retained_effect_not_demonstrated_by_test"
    else:
        retained = "not_determined"

    record: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "tool": {
            "name": "pqbits_git_spike",
            "version": VERSION,
            "runtime": "python-standard-library-plus-git",
            "generative_ai_runtime": False,
        },
        "repository": {
            "name": repo.name,
            "origin": _origin(repo),
            "working_tree_modified": bool(_git(repo, "status", "--porcelain").stdout),
        },
        "snapshots": {"base": base, "target": target, "heldout": heldout},
        "declared_claims": claims,
        "evidence": {
            "changed_files": changes,
            "file_counts": {
                "base": len(base_files),
                "target": len(target_files),
                "unchanged_paths": len((base_files & target_files) - changed_target_paths),
            },
            "dependency_manifests": {
                "base": _manifest_evidence(repo, base["commit"]),
                "target": _manifest_evidence(repo, target["commit"]),
            },
            "source_resolution": source_evidence,
            "candidate_path_observation": {
                "declared_paths": candidate_paths,
                "changed_target_paths": sorted(changed_target_paths),
                "declared_paths_observed_changed": sorted(set(candidate_paths) & changed_target_paths),
            },
            "tests": tests,
        },
        "stages": {
            "declared_source": "recorded" if claims.get("declared_sources") else "not_declared",
            "admitted_provenance": source_evidence["status"],
            "observed_uptake": "observed_change_set" if changes else "no_change_observed",
            "heldout_effect": heldout_effect,
            "retained_or_retired": retained,
        },
        "transformation_dimensions": {
            "pre_transform_inheritance": {
                "status": "recorded_baseline_snapshot",
                "baseline_commit": base["commit"],
                "baseline_tree": base["tree"],
            },
            "retained_post_transform_inheritance": {
                "status": "not_quantitatively_estimated",
            },
            "new_design_contribution": {
                "status": "declared_candidate_boundary" if candidate else "not_declared",
                "claim": candidate,
                "warning": "Changed paths do not by themselves prove a new design contribution.",
            },
            "degradation_loss_or_synergy_gain": {
                "status": functional_delta,
                "warning": "This status is limited to the declared pass/fail test scope.",
            },
        },
        "limitations": [
            "Local Git evidence does not prove historical causation or authorship.",
            "Changed lines or files do not by themselves establish design originality or fair credit.",
            "Held-out evidence is valid only for the supplied snapshot and test command.",
            "The spike does not inspect submodules, remote repositories, signatures, or trusted timestamps.",
            "No monetary entitlement or recognition weight is calculated.",
        ],
    }
    record["integrity"] = {
        "algorithm": "sha256",
        "canonicalization": "sorted-key compact UTF-8 JSON excluding integrity",
        "digest": _canonical_digest(record),
    }
    return record


def render_report(record: dict[str, Any]) -> str:
    snapshots = record["snapshots"]
    evidence = record["evidence"]
    stages = record["stages"]
    tests = evidence["tests"]
    lines = [
        "# PQ-Bits software provenance spike report",
        "",
        f"Repository: `{record['repository']['name']}`",
        f"Base: `{snapshots['base']['commit']}`",
        f"Target: `{snapshots['target']['commit']}`",
        f"Held-out: `{snapshots['heldout']['commit']}`" if snapshots["heldout"] else "Held-out: not supplied",
        "",
        "## Evidence summary",
        "",
        f"- Changed paths: {len(evidence['changed_files'])}",
        f"- Baseline dependency manifests: {len(evidence['dependency_manifests']['base'])}",
        f"- Target dependency manifests: {len(evidence['dependency_manifests']['target'])}",
    ]
    if tests:
        for name in ("base", "target", "heldout"):
            if name in tests:
                lines.append(f"- {name} test: {tests[name]['status']}")
    lines.extend(["", "## Evidence stages", ""])
    for name, status in stages.items():
        lines.append(f"- `{name}`: `{status}`")
    lines.extend([
        "",
        "## Interpretation boundary",
        "",
        "This record preserves a reproducible local comparison. It does not prove design originality, authorship, legal ownership, fair credit, or financial entitlement. A held-out result applies only to the supplied snapshot and test command.",
        "",
        f"Integrity digest: `{record['integrity']['digest']}`",
        "",
    ])
    return "\n".join(lines)


def _write_outputs(record: dict[str, Any], output: Path, force: bool) -> None:
    output.mkdir(parents=True, exist_ok=True)
    evidence_path = output / "evidence.json"
    report_path = output / "report.md"
    existing = [path for path in (evidence_path, report_path) if path.exists()]
    if existing and not force:
        raise SpikeError(f"Refusing to overwrite existing output: {existing[0]}")
    evidence_path.write_text(json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    report_path.write_text(render_report(record), encoding="utf-8")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    analyze_parser = subparsers.add_parser("analyze", help="create a bounded Git evidence bundle")
    analyze_parser.add_argument("--repo", type=Path, required=True)
    analyze_parser.add_argument("--base", required=True)
    analyze_parser.add_argument("--target", required=True)
    analyze_parser.add_argument("--heldout")
    analyze_parser.add_argument("--claims", type=Path)
    analyze_parser.add_argument("--test-command")
    analyze_parser.add_argument("--allow-test-execution", action="store_true")
    analyze_parser.add_argument("--timeout", type=int, default=120)
    analyze_parser.add_argument("--out", type=Path, required=True)
    analyze_parser.add_argument("--force", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        record = analyze(
            args.repo, args.base, args.target, args.heldout, args.claims,
            args.test_command, args.allow_test_execution, args.timeout,
        )
        _write_outputs(record, args.out, args.force)
    except SpikeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({
        "evidence": str(args.out / "evidence.json"),
        "report": str(args.out / "report.md"),
        "digest": record["integrity"]["digest"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

