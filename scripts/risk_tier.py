#!/usr/bin/env python3
"""Codex 위험도 판정. Git/규칙 오류를 낮은 위험도로 바꾸지 않는다."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from source_tools import load_source


def policy(tier):
    return {'tier': tier, 'max_rounds': 1 if tier == 'T0' else 2,
            'cross_review': 'release-bundle' if tier == 'T0' else 'required',
            'gate': 'v1' if tier == 'T2c' else 'none',
            'v2': False, 'pass': 'H0 M0 + required checks',
            'provider': 'Claude (existing subscription login)',
            'recheck_scope': 'previous H/M findings + repair diff'}


def git(repo, *args):
    result = subprocess.run(['git', '-C', str(repo), *args], capture_output=True)
    if result.returncode:
        raise ValueError('Git 조회 실패: ' + ' '.join(args[:2]))
    return result.stdout


def classify(repo, files, rng=None, staged=False):
    module = load_source('risk-tier.py')
    config = repo / '.harness/risk-tiers.json'
    data = {}
    if config.exists():
        data = json.loads(config.read_text())
        if not isinstance(data, dict) or set(data) - {*module.ORDER, 'replace'}:
            raise ValueError('위험도 규칙 형식 오류')
        for key, value in data.items():
            if not isinstance(value, list) or any(not isinstance(p, str) or not p for p in value):
                raise ValueError('위험도 규칙은 비어 있지 않은 문자열 목록이어야 합니다.')
            if key == 'replace' and set(value) - set(module.ORDER):
                raise ValueError('알 수 없는 대체 위험도')
    rules = {key: list(data.get(key, [])) + ([] if key in data.get('replace', []) else list(value))
             for key, value in module.DEFAULT.items()}
    rows = []
    for name in files:
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('저장소 밖의 변경 경로')
        tier, rule = 'T1', '**/*'
        if name.lower().endswith(module.DOC_EXT):
            tier, rule = 'T0', '문서·스타일·이미지 확장자'
        else:
            matched = [(t, pat) for t in ('T2c', 'T2', 'T0', 'T1') for pat in rules[t]
                       if module.match(name, pat, dirs=t == 'T2c')]
            if matched:
                tier, rule = matched[0]
        if 'migrations/' in name and name.endswith('.sql'):
            # Git 범위·스테이징은 작업 파일 대신 그 시점의 SQL 내용을 검사한다.
            blobs = []
            if staged:
                refs = [':']
            elif rng:
                refs = [git(repo, 'rev-parse', rng.split('..')[0] or 'HEAD').decode().strip(),
                        git(repo, 'rev-parse', rng.split('..')[-1] or 'HEAD').decode().strip()]
            else:
                refs = ['HEAD', ':']
                path = repo / name
                if path.is_file():
                    blobs.append(path.read_text(encoding='utf-8', errors='replace'))
            for ref in refs:
                spec = f':{name}' if ref == ':' else f'{ref}:{name}'
                if subprocess.run(['git', '-C', str(repo), 'cat-file', '-e', spec], capture_output=True).returncode == 0:
                    blobs.append(git(repo, 'show', spec).decode('utf-8', errors='replace'))
            if any(module.DESTRUCTIVE.search(blob) for blob in blobs):
                tier, rule = 'T2c', '선택한 Git 시점의 파괴적 마이그레이션'
        rows.append({'path': name, 'tier': tier, 'rule': rule})
    tier = max((r['tier'] for r in rows), key=module.ORDER.get, default='T0')
    return {'tier': tier, 'grade': {'T0': 'M', 'T1': 'M', 'T2': 'L', 'T2c': 'XL'}[tier],
            'verification': policy(tier), 'files': rows}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, default=Path.cwd())
    group = p.add_mutually_exclusive_group()
    group.add_argument('--range', dest='rng')
    group.add_argument('--staged', action='store_true')
    p.add_argument('--json', action='store_true')
    p.add_argument('files', nargs='*')
    a = p.parse_intermixed_args(argv)
    repo = a.repo.resolve()
    if Path(git(repo, 'rev-parse', '--show-toplevel').decode().strip()).resolve() != repo:
        raise ValueError('--repo에는 실제 Git 루트를 지정하세요.')
    if a.files and (a.rng or a.staged):
        raise ValueError('파일 목록과 Git 범위를 동시에 지정할 수 없습니다.')
    if a.files:
        files = a.files
    elif a.rng:
        if a.rng.count('..') != 1 or '...' in a.rng:
            raise ValueError('--range에는 기준..대상 형식을 지정하세요.')
        if any(ref.startswith('-') or any(c.isspace() for c in ref) for ref in a.rng.split('..')):
            raise ValueError('유효하지 않은 Git 범위')
        files = git(repo, 'diff', '--name-only', '-z', a.rng, '--').decode().split('\0')
    elif a.staged:
        files = git(repo, 'diff', '--cached', '--name-only', '-z').decode().split('\0')
    else:
        files = (git(repo, 'diff', 'HEAD', '--name-only', '-z') +
                 git(repo, 'ls-files', '--others', '--exclude-standard', '-z')).decode().split('\0')
    result = classify(repo, sorted({f for f in files if f}), a.rng, a.staged)
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"위험도 {result['tier']} · 등급 {result['grade']} · 최대 {result['verification']['max_rounds']}회 · 게이트 {result['verification']['gate']}")
        for row in result['files']:
            print(f"{row['tier']} {row['path']}: {row['rule']}")
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(f'UNVERIFIED: {exc}', file=sys.stderr)
        sys.exit(2)
