#!/usr/bin/env python3
"""Read-only local harness/CLI diagnostics; no model calls or credential values."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib
from install_global import ROOT, find_binary


def cli_check(cli, args):
    try:
        result = subprocess.run([str(cli), *args], capture_output=True, text=True, timeout=15)
        if args == ['--version']:
            return {'ok': result.returncode == 0, 'version': result.stdout.strip()[:120]}
        status = (result.stdout + result.stderr).lower()
        method = 'ChatGPT subscription' if 'chatgpt' in status else ('API key' if 'api key' in status else 'unconfirmed')
        return {'ok': result.returncode == 0, 'method': method}  # No auth diagnostic contents.
    except (OSError, subprocess.TimeoutExpired):
        return {'ok': False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project', type=Path, default=Path.cwd())
    p.add_argument('--codex-home', type=Path, help='진단할 기존 Codex 설정 폴더. 인증 값은 읽지 않는다.')
    a = p.parse_args()
    project = a.project.expanduser().resolve()
    result = {'project': str(project), 'source': str(ROOT)}
    try:
        cli = find_binary(Path.home())
        result.update(actual_codex=str(cli), version=cli_check(cli, ['--version']),
                      login=cli_check(cli, ['login', 'status']))
    except (OSError, ValueError) as exc:
        result['cli_error'] = str(exc)
    manifest = json.loads((ROOT / '.codex/organization.json').read_text())
    result.update(source_commit=manifest['source_commit'], source_roles=len(manifest['source_roles']),
                  source_skills=len(manifest['source_skills']))
    global_path = (a.codex_home or Path(os.environ.get('CODEX_HOME') or str(Path.home() / '.codex'))).expanduser().resolve()
    result['active_codex_config_directory'] = str(global_path)
    agents = global_path / 'AGENTS.md'
    result['global_chief_instructions'] = agents.is_file() and 'ju-global:start' in agents.read_text()
    config = global_path / 'config.toml'
    if config.is_file():
        data = tomllib.loads(config.read_text())
        result['hooks_feature_explicitly_disabled'] = data.get('features', {}).get('hooks') is False
        hooks = data.get('hooks', {})
        result['watch_registered'] = all(any('scripts/watch.py' in str(h.get('command', ''))
                                             for group in hooks.get(event, []) for h in group.get('hooks', []))
                                         for event in ('PreToolUse', 'PostToolUse'))
    result['hook_trust_and_execution'] = 'NOT VERIFIED: inspect /hooks and actual events in Codex'
    result['project_review_scripts'] = {}
    for name in ('review-packet.sh', 'codex-review.sh'):
        path = project / 'scripts' / name
        if path.is_file():
            text = path.read_text()
            result['project_review_scripts'][name] = {'exists': True,
                'uses_call_codex': 'call-codex.py' in text,
                'uses_new_packet_adapter': 'cross_codex.py' in text,
                'xhigh_present': 'xhigh' in text,
                'explicit_cwd_option_present': '--cwd' in text or '--cd' in text or '-C ' in text,
                'json_events_present': '--json' in text}
        else:
            result['project_review_scripts'][name] = {'exists': False}
    result['model_review_and_elapsed'] = 'NOT RUN by doctor; last recorded result is separate evidence'
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get('login', {}).get('ok') and result.get('version', {}).get('ok') else 2


if __name__ == '__main__':
    sys.exit(main())
