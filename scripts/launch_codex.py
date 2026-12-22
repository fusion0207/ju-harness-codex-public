#!/usr/bin/env python3
"""Bootstrap the full organization before starting the actual Codex executable."""
import os
from pathlib import Path
import subprocess
import sys
import install

ADMIN = {"login", "logout", "mcp", "plugin", "completion", "update", "doctor", "features",
         "help", "app-server", "agents", "debug", "cloud", "sandbox", "remote-control"}


def target_for(args, cwd):
    if any(a in ("--help", "-h", "--version", "-V") for a in args):
        return None
    positional = []
    target = Path(cwd)
    skip = False
    for i, arg in enumerate(args):
        if skip:
            skip = False
            continue
        if arg == "--":
            break
        if arg in ("-C", "--cd"):
            if i + 1 >= len(args):
                raise ValueError("Missing project path.")
            target = Path(args[i + 1]).expanduser()
            if not target.is_absolute():
                target = Path(cwd) / target
            skip = True
        elif arg.startswith("--cd="):
            target = Path(arg.split("=", 1)[1]).expanduser()
            if not target.is_absolute():
                target = Path(cwd) / target
        elif arg in ("-c", "--config", "-m", "--model", "-p", "--profile", "-s", "--sandbox",
                     "-a", "--ask-for-approval", "--remote", "--add-dir", "--enable", "--disable"):
            skip = True
        elif not arg.startswith('-'):
            positional.append(arg)
    if positional and positional[0] in ADMIN:
        return None
    # Do not bootstrap the shared /workspace directory or an arbitrary non-project cwd.
    result = subprocess.run(["git", "-C", str(target), "rev-parse", "--show-toplevel"],
                            capture_output=True, text=True)
    if result.returncode:
        return None
    return Path(result.stdout.strip())


def main():
    if len(sys.argv) < 2:
        print("Missing actual Codex binary", file=sys.stderr)
        return 2
    binary = Path(sys.argv[1]).resolve()
    args = sys.argv[2:]
    try:
        target = target_for(args, Path.cwd())
        # The source checkout already contains the complete organization.
        if target is not None and target.resolve() != Path(install.__file__).resolve().parents[1]:
            changed = install.install(target)
            if changed:
                print(f"Codex 하네스 자동 구성: {target} ({len(changed)} files)", file=sys.stderr)
        os.execv(str(binary), [str(binary), *args])
    except (OSError, ValueError) as exc:
        print(f"Codex 하네스 자동 구성 미완료: {exc}; 기존 파일 보존", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
