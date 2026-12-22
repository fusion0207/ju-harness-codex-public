#!/usr/bin/env python3
"""Explicit Codex watch checkpoint using the unchanged upstream watch policy.

Reads native Codex hook JSON on stdin, normalizes tools, reuses source policy.
"""
import argparse
import importlib.util
import json
import io
import re
import os
from pathlib import Path
import sys


def normalize(data):
    data = dict(data)
    tool = str(data.get('tool_name') or '').rsplit('.', 1)[-1]
    aliases = {'exec_command': 'Bash', 'shell': 'Bash', 'shell_command': 'Bash',
               'apply_patch': 'Edit', 'send_message': 'SendMessage'}
    data['tool_name'] = aliases.get(tool, tool)
    data['agent_type'] = str(data.get('agent_type') or '').replace('_', '-')
    args = dict(data.get('tool_input') or {})
    if data['tool_name'] == 'Bash':
        if 'command' not in args and isinstance(args.get('cmd'), str):
            args['command'] = args['cmd']
        response = data.get('tool_response')
        if isinstance(response, str):
            match = re.search(r'(?:Process exited with code|exit_code["\\]?\s*[:=])\s*(\d+)', response)
            if match:
                data['tool_response'] = {'exit_code': int(match[1]), 'output': response}
    data['tool_input'] = args
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase', choices=['pre', 'post'])
    p.add_argument('--project', type=Path)
    a = p.parse_args()
    data = json.load(sys.stdin)
    if not isinstance(data, dict):
        p.error("Hook input must be an object.")
    data = normalize(data)
    root = (a.project or Path(data.get("cwd") or Path.cwd())).resolve()
    if not root.is_dir():
        p.error('Project directory missing.')
    source = root / '.codex/ju-source/libs/ju_watch.py'
    if not source.is_file():
        source = Path(__file__).resolve().parents[1] / '.codex/ju-source/libs/ju_watch.py'
    if not source.is_file():
        p.error('Source watch policy missing; install the full organization first.')
    state = root / '.harness/watch'
    if any(path.is_symlink() for path in (root / '.harness', state)):
        p.error('Watch state symlink preserved; choose a safe project.')
    os.environ['JU_WATCH_DIR'] = str(state)
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location('ju_watch', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sys.stdin = io.StringIO(json.dumps(data))
    return module.main([a.phase])


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(f'[ju-watch] checkpoint unavailable: {exc}', file=sys.stderr)
        sys.exit(0)
