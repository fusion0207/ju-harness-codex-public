#!/usr/bin/env python3
"""Commit-bound, provider-neutral handoff. Never commits, resets or pushes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def git(project, *args):
    return subprocess.check_output(["git", "-C", str(project), *args], text=True).strip()


def state(project):
    root = Path(git(project, "rev-parse", "--show-toplevel")).resolve()
    if root != project.resolve():
        raise ValueError("Use the actual repository root.")
    commit = git(root, "rev-parse", "HEAD")
    receipt_path = root / '.harness/bootstrap-receipt.json'
    allowances = {}
    if receipt_path.exists():
        receipt = json.loads(receipt_path.read_text())
        if not isinstance(receipt, dict) or receipt.get('schema') != 1:
            raise ValueError('Invalid bootstrap receipt; preserve and diagnose it.')
        if receipt.get('commit') == commit:
            allowances = receipt.get('files', {})
            if not isinstance(allowances, dict):
                raise ValueError('Invalid bootstrap file hashes.')
    raw = subprocess.check_output(['git', '-C', str(root), 'status', '--porcelain=v1', '-z',
                                   '--untracked-files=all']).decode()
    records = [r for r in raw.split('\0') if r]
    setup = []
    dirty = False
    for record in records:
        status, relative = record[:2], record[3:]
        # Rename/copy and deletions are never produced by installation.
        if any(c in status for c in ('R', 'C', 'D')) or relative not in allowances:
            dirty = True
            continue
        path = root / relative
        if (not path.is_file() or path.is_symlink()
                or hashlib.sha256(path.read_bytes()).hexdigest() != allowances[relative]):
            dirty = True
        else:
            if status[0] not in (' ', '?'):
                staged = subprocess.run(['git', '-C', str(root), 'show', ':' + relative], capture_output=True)
                if staged.returncode or hashlib.sha256(staged.stdout).hexdigest() != allowances[relative]:
                    dirty = True
                    continue
            setup.append(relative)
    return {'commit': commit, 'branch': git(root, 'branch', '--show-current'),
            'dirty': dirty, 'verified_bootstrap_files': setup}


def create(project, brief, target):
    current = state(project)
    if current["dirty"]:
        raise ValueError("Commit intended work first; preserve other local files. No automatic commit.")
    required = ("goal", "next_steps", "constraints", "checks", "open_issues")
    if not isinstance(brief, dict) or any(k not in brief for k in required):
        raise ValueError("Brief needs goal, next_steps, constraints, checks, open_issues.")
    if not isinstance(brief["goal"], str) or not brief["goal"].strip():
        raise ValueError("goal must be a nonempty string.")
    if any(not isinstance(brief[k], list) for k in required[1:]):
        raise ValueError("next_steps, constraints, checks, open_issues must be lists.")
    return {"schema": 1, "target": target, **current, "brief": brief}


def validate(project, baton):
    if not isinstance(baton, dict) or baton.get("schema") != 1 or baton.get("target") not in ("codex", "claude"):
        raise ValueError("Unsupported baton schema or target.")
    current = state(project)
    if current["commit"] != baton.get("commit") or current["dirty"]:
        raise ValueError("Stale or dirty checkout: compare changes before continuing; do not reset.")
    create(project, baton.get("brief"), baton["target"])
    return current


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project", type=Path, required=True)
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("create")
    c.add_argument("--brief", type=Path, required=True)
    c.add_argument("--target", choices=["codex", "claude"], required=True)
    c.add_argument("--output", type=Path, required=True)
    v = sub.add_parser("validate")
    v.add_argument("--baton", type=Path, required=True)
    a = p.parse_args()
    try:
        if a.command == "create":
            baton = create(a.project, json.loads(a.brief.read_text()), a.target)
            a.output.parent.mkdir(parents=True, exist_ok=True)
            with a.output.open("x", encoding="utf-8") as f:
                json.dump(baton, f, ensure_ascii=False, indent=2)
            print(f"Saved {a.output.resolve()} (transfer separately; ignored runtime file)")
        else:
            validate(a.project, json.loads(a.baton.read_text()))
            current = state(a.project)
            print(f"PASS: exact commit, application clean; {len(current['verified_bootstrap_files'])} verified setup files. "
                  "Read brief and project instructions next.")
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"UNVERIFIED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
