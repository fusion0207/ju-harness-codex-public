#!/usr/bin/env python3
"""Codex 실장과 사용자 표시 호칭을 조회하거나 변경한다."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

DEFAULTS = {'lead_name_ko': '실장', 'user_title': '사용자님'}
ENV = {'lead_name_ko': 'JU_LEAD_NAME', 'user_title': 'JU_USER_TITLE'}


def label(text):
    if not isinstance(text, str) or not re.fullmatch(r'[\w가-힣][\w가-힣 .-]{0,19}', text.strip()):
        raise ValueError('호칭은 글자나 숫자로 시작하고 공백, 점, 밑줄, 붙임표를 포함해 20자 이내로 입력하세요.')
    return text.strip()


def read_labels(path):
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('호칭 설정 경로의 심볼릭 링크를 보존했습니다.')
    if not path.exists():
        return {}
    if not path.is_file():
        raise ValueError('호칭 설정에는 일반 파일만 사용합니다.')
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or set(data) - DEFAULTS.keys():
        raise ValueError('기존 설정을 보존했습니다. lead_name_ko, user_title만 지원합니다.')
    return {k: label(v) for k, v in data.items()}


def update(path, lead=None, title=None, reset=False):
    current = read_labels(path)
    root = path.parent.parent
    if root.is_dir():
        tracked = subprocess.run(['git', '-C', str(root), 'ls-files', '--', str(path.relative_to(root))],
                                 capture_output=True)
        if tracked.stdout or (tracked.returncode and (root / '.git').exists()):
            raise ValueError('호칭 파일의 Git 추적 상태를 확인하세요. 개인 설정은 추적하지 않습니다.')
    if reset:
        if lead is not None or title is not None:
            raise ValueError('초기화와 변경은 따로 실행하세요.')
        current = {}
    for k, v in (('lead_name_ko', lead), ('user_title', title)):
        if v is not None:
            current[k] = label(v)
    return (json.dumps(current, ensure_ascii=False, indent=2) + '\n').encode()


def user_file():
    home = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')
    if not home.is_absolute():
        raise ValueError('CODEX_HOME은 절대경로를 사용하세요.')
    # Resolve the user-selected base only. Still reject links below it.
    return home.resolve() / 'ju-harness/persona.json'


def resolve(project):
    names = {**DEFAULTS, **read_labels(user_file()),
             **read_labels(project / '.harness/persona.json')}
    for key, env in ENV.items():
        if os.environ.get(env):
            names[key] = label(os.environ[env])
    return names


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--project', type=Path, default=Path.cwd())
    ap.add_argument('--scope', choices=['project', 'user'], default='project')
    ap.add_argument('--lead-name')
    ap.add_argument('--user-title')
    ap.add_argument('--reset', action='store_true')
    a = ap.parse_args()
    project = a.project.expanduser().resolve(strict=True)
    if not project.is_dir():
        raise ValueError('실제 프로젝트 폴더를 지정하세요.')
    path = user_file() if a.scope == 'user' else project / '.harness/persona.json'
    if a.reset or a.lead_name is not None or a.user_title is not None:
        if a.scope == 'project' and not (project / '.codex/organization.json').is_file():
            raise ValueError('먼저 대상에 하네스를 설치하세요.')
        resolve(project)  # Detect invalid settings before writing either scope.
        # Both the checkout and installed project contain the same write helpers.
        helpers = next(p / '.agents/skills/harness/scripts' for p in Path(__file__).resolve().parents
                       if (p / '.agents/skills/harness/scripts/common.py').is_file())
        sys.path.insert(0, str(helpers))
        from common import apply_files
        apply_files({path: update(path, a.lead_name, a.user_title, a.reset)})
    print(json.dumps(resolve(project), ensure_ascii=False))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, StopIteration) as exc:
        print(f'호칭 설정 확인 필요: {exc}', file=sys.stderr)
        sys.exit(2)
