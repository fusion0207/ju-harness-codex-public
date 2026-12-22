#!/usr/bin/env python3
"""Install self-contained JU skills/roles without overwriting user files."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tomllib
import bootstrap_upstream as base
import persona

START = "<!-- ju-harness:start -->"
END = "<!-- ju-harness:end -->"


def install(target, dry_run=False, *, lead_name=None, user_title=None):
    target = base.safe_path(target.expanduser()).resolve()
    root = Path(__file__).resolve().parents[1]
    if not target.is_dir():
        raise ValueError("Target must already exist.")
    baselines = json.loads((root / ".codex/upgrade-baselines.json").read_text())
    managed_receipt = target / ".harness/install-receipt.json"
    previous = json.loads((base.existing_bytes(managed_receipt) or b'{"files":{}}').decode())
    if not isinstance(previous.get("files"), dict):
        raise ValueError("Malformed install receipt; preserved.")
    if (root / ".codex/ju-source/config/persona.json").exists():
        raise ValueError("Local persona in archived source. Use scripts/persona.py and preserve the original separately.")
    names = base.agent_names(target)
    payload = {}
    sources = [p for p in (root / ".agents/skills").rglob("*") if p.is_file()
               and "__pycache__" not in p.parts and p.suffix != ".pyc"]
    sources += list((root / ".codex/agents").glob("*.toml"))
    sources += [root / ".codex/organization.json"]
    sources += [p for p in (root / ".codex/ju-source").rglob("*") if p.is_file()
                and "__pycache__" not in p.parts and p.suffix != ".pyc"]
    sources += [root / "scripts" / n for n in ("persona.py", "handoff.py", "cross_claude.py", "loop.py", "cross_codex.py", "watch.py",
                                             "source_tools.py", "risk_tier.py", "kb_search.py", "stage_time.py")]
    sources += [p for p in (root / "docs").glob("*") if p.is_file()]
    sources += list((root / "licenses").glob("*"))
    for source in sources:
        relative = source.relative_to(root)
        # Project-local helper namespace avoids collisions with application scripts.
        if relative.parts[0] == "scripts":
            relative = Path(".agents/skills/ju-orchestrator/scripts") / source.name
        elif relative.parts[0] in ("docs", "licenses"):
            relative = Path(".agents/skills/ju-orchestrator/references") / relative
        path = base.safe_path(target / relative)
        content = source.read_bytes()
        if source.parent == root / ".codex/agents":
            name = tomllib.loads(content.decode())["name"]
            if name in names and names[name] != path:
                raise ValueError(f"Duplicate agent name: {name}")
        old = base.existing_bytes(path)
        if old is not None and old != content:
            digest = hashlib.sha256(old).hexdigest()
            rel = str(relative)
            known = baselines.get(rel, []) + [previous["files"].get(rel)]
            if digest not in known:
                raise ValueError(f"Conflict, preserved: {path}")
        payload[path] = content
    path = base.safe_path(target / "AGENTS.md")
    old = (base.existing_bytes(path) or b"").decode()
    block = (root / "AGENTS.md").read_text().split(START)[1].split(END)[0]
    block = START + block + END + "\n"
    if START in old or END in old:
        if old.count(START) != 1 or old.count(END) != 1 or old.index(START) > old.index(END):
            raise ValueError("Invalid JU instruction markers.")
        existing = old[old.index(START):old.index(END) + len(END)]
        if existing != block.rstrip():
            known = baselines.get('AGENTS.md#ju-harness', [])
            if hashlib.sha256(existing.encode()).hexdigest() not in known:
                raise ValueError("Existing JU instructions differ; review an explicit upgrade.")
            merged = old.replace(existing, block.rstrip(), 1)
        else:
            merged = old
    else:
        merged = old + ("\n\n" if old else "") + block
    payload[path] = merged.encode()
    path = base.safe_path(target / ".codex/config.toml")
    payload[path] = base.merge_config((base.existing_bytes(path) or b"").decode()).encode()
    path = base.safe_path(target / ".gitignore")
    old = (base.existing_bytes(path) or b"").decode()
    lines = old.splitlines()
    additions = [v for v in (".harness/", "_workspace/", "__pycache__/") if v not in lines]
    payload[path] = (old + (("\n" if old and not old.endswith("\n") else "") +
                     "\n".join(additions) + "\n" if additions else "")).encode()
    payload[base.safe_path(managed_receipt)] = (json.dumps({"schema": 1, "files": {str(p.relative_to(target)): hashlib.sha256(data).hexdigest() for p, data in payload.items()}}, sort_keys=True, indent=2) + "\n").encode()
    # Local preferences are never managed, hashed in a receipt or copied from source.
    if lead_name is not None or user_title is not None:
        pref = base.safe_path(target / '.harness/persona.json')
        payload[pref] = persona.update(pref, lead_name, user_title)
    # First Codex startup adds setup files after Claude committed the application.
    # Attest only changes whose pre-install bytes matched HEAD (or were absent).
    # Never hide pre-existing user edits behind the bootstrap receipt.
    head = subprocess.run(["git", "-C", str(target), "rev-parse", "HEAD"], capture_output=True, text=True)
    # Only remove unchanged, previously installed paths from known releases.
    retire = {}
    for rel, digest in previous["files"].items():
        if Path(rel).is_absolute() or '..' in Path(rel).parts:
            raise ValueError("Invalid install receipt path")
        if target / rel in payload:
            continue
        allowed = baselines.get("retired", {}).get(hashlib.sha256(rel.encode()).hexdigest(), [])
        if digest in allowed:
            path = base.safe_path(target / rel)
            data = base.existing_bytes(path)
            if data is not None and hashlib.sha256(data).hexdigest() == digest:
                retire[path] = data
    changed = base.apply_files(payload, dry_run=True, retire=retire)
    receipt_path = base.safe_path(target / ".harness/bootstrap-receipt.json")
    receipt = {"schema": 1, "commit": head.stdout.strip() if head.returncode == 0 else None, "files": {}}
    baseline_paths = set()
    if head.returncode == 0:
        tree = subprocess.check_output(['git', '-C', str(target), 'ls-tree', '-r', '-z', '--name-only', 'HEAD'])
        baseline_paths = set(tree.decode().split('\0'))
    previous_receipt = base.existing_bytes(receipt_path)
    if previous_receipt is not None:
        old_receipt = json.loads(previous_receipt)
        if not isinstance(old_receipt, dict) or old_receipt.get('schema') != 1:
            raise ValueError("Malformed bootstrap receipt; preserved.")
        if old_receipt.get('commit') == receipt['commit']:
            receipt['files'] = dict(old_receipt.get('files', {}))
    for path in changed:
        relative = str(path.relative_to(target))
        old = base.existing_bytes(path)
        if relative == '.harness/persona.json':
            continue
        if path in retire:
            receipt['files'].pop(relative, None)
            continue
        if relative in baseline_paths:
            committed = subprocess.check_output(["git", "-C", str(target), "show", f"HEAD:{relative}"])
            eligible = old == committed
        else:
            eligible = old is None
        if eligible:
            receipt['files'][relative] = hashlib.sha256(payload[path]).hexdigest()
        else:
            receipt['files'].pop(relative, None)
    if changed:
        payload[receipt_path] = (json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode()
    return base.apply_files(payload, dry_run=dry_run, retire=retire)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target", type=Path, required=True)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--lead-name", help="프로젝트에서 실장을 부를 이름")
    p.add_argument("--user-title", help="실장이 사용자를 부를 호칭")
    a = p.parse_args()
    try:
        changed = install(a.target, a.dry_run, lead_name=a.lead_name, user_title=a.user_title)
        print(f"{len(changed)} files {'planned' if a.dry_run else 'changed'}; open a new session in target.")
        return 0
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
