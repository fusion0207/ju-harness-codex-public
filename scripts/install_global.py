#!/usr/bin/env python3
"""One-time user/ancestor setup for automatic chief intake and project bootstrap."""
import argparse
import os
import json
import tomllib
from pathlib import Path
import shlex
import sys
import hashlib
import re

if sys.version_info < (3, 11):
    raise SystemExit("Python 3.11+ required. On macOS: brew install python@3.12, then run this installer with python3.12.")

import bootstrap_upstream as base

ROOT = Path(__file__).resolve().parents[1]
START, END = "<!-- ju-global:start -->", "<!-- ju-global:end -->"


def merge(current, block, legacy=()):
    if START not in current and END not in current:
        return current + ("\n\n" if current else "") + block
    if current.count(START) != 1 or current.count(END) != 1 or current.index(START) > current.index(END):
        raise ValueError("Malformed global markers; preserved.")
    existing = current[current.index(START):current.index(END) + len(END)]
    # 생성된 지침의 Python 인터프리터만 옛 경로인 경우. 다른 문구·설정 편집은 허용하지 않는다.
    for known in (block.rstrip(), *legacy):
        marker = shlex.quote(sys.executable) + ' ' + shlex.quote(str(ROOT / 'scripts/install.py'))
        if marker not in known:
            continue
        pattern = re.escape(known).replace(re.escape(marker),
                    r'(?P<python>[^`\n]+) ' + re.escape(shlex.quote(str(ROOT / 'scripts/install.py'))), 1)
        match = re.fullmatch(pattern, existing)
        if match:
            try:
                interpreter = shlex.split(match['python'])
            except ValueError:
                continue
            if len(interpreter) == 1 and Path(interpreter[0]).is_absolute():
                legacy = (*legacy, existing)
                break
    if existing != block.rstrip() and existing not in legacy:
        raise ValueError("Existing global block differs; explicit upgrade review required.")
    return current.replace(existing, block.rstrip(), 1)


def actual_binary(path, seen=None):
    path = Path(path).expanduser().resolve()
    seen = set() if seen is None else seen
    if path in seen:
        raise ValueError("Recursive Codex launcher; preserved.")
    seen.add(path)
    if not path.is_file() or not os.access(path, os.X_OK):
        raise ValueError(f"Executable Codex CLI not found: {path}")
    # Recover only our exact shell launcher; never execute arbitrary discovery code.
    if path.stat().st_size < 4096:
        try:
            body = path.read_text()
        except UnicodeError:
            body = ""
        if body.startswith("#!/bin/sh\nexec ") and len(body.splitlines()) == 2:
            tokens = shlex.split(body.splitlines()[1])
            if len(tokens) == 5 and tokens[0] == "exec" and tokens[2] == str(ROOT / "scripts/launch_codex.py") and tokens[4] == "$@":
                return actual_binary(tokens[3], seen)
    return path


def find_binary(location):
    candidates = [Path(p) / "codex" for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    candidates += [location / ".local/bin/codex", Path("/opt/homebrew/bin/codex"), Path("/usr/local/bin/codex")]
    for candidate in candidates:
        if candidate.exists():
            try:
                return actual_binary(candidate)
            except ValueError:
                # 이전 실제 CLI가 사라진 관리 실행기는 건너뛰고 PATH의 실제 CLI를 찾는다.
                if managed_launcher(candidate):
                    continue
                raise
    raise ValueError("Codex CLI not found in PATH or standard macOS locations. Use --codex /absolute/path/to/codex.")


def managed_launcher(path):
    """다른 사용자 명령은 인식하지 않고 정확한 생성 실행기만 검사한다."""
    try:
        path = Path(path)
        if not path.is_file() or path.stat().st_size > 4096:
            return False
        lines = path.read_text().splitlines()
        tokens = shlex.split(lines[1]) if len(lines) == 2 and lines[0] == '#!/bin/sh' else []
        return (len(tokens) == 5 and tokens[0] == 'exec'
                and Path(tokens[1]).is_absolute()
                and tokens[2] == str(ROOT / 'scripts/launch_codex.py')
                and Path(tokens[3]).is_absolute() and tokens[4] == '$@')
    except (OSError, UnicodeError, ValueError):
        return False


def watch_config(current):
    # Append dedicated groups without rewriting existing model, permissions or hooks.
    start, end = '# ju-watch:start', '# ju-watch:end'
    tomllib.loads(current)
    lines = [start]
    for event, phase in (('PreToolUse', 'pre'), ('PostToolUse', 'post')):
        cmd = ' '.join(shlex.quote(v) for v in (sys.executable, str(ROOT / 'scripts/watch.py'), phase))
        lines += [f'[[hooks.{event}]]', 'matcher = "*"', f'[[hooks.{event}.hooks]]',
                  'type = "command"', 'command = ' + json.dumps(cmd), 'timeout = 5']
    block = '\n'.join(lines + [end]) + '\n'
    if start in current or end in current:
        if current.count(start) != 1 or current.count(end) != 1 or current.index(start) > current.index(end):
            raise ValueError('Malformed watch markers; preserved.')
        existing = current[current.index(start):current.index(end)+len(end)]
        if existing != block.rstrip():
            # 알려진 생성 형식에서 Python 경로만 바뀐 경우를 허용한다. 다른 사용자 편집은 보존한다.
            old_data, expected = tomllib.loads(existing), tomllib.loads(block)
            try:
                for event, phase in (('PreToolUse', 'pre'), ('PostToolUse', 'post')):
                    hook = old_data['hooks'][event][0]['hooks'][0]
                    parts = shlex.split(hook['command'])
                    if len(parts) != 3 or parts[1:] != [str(ROOT / 'scripts/watch.py'), phase]:
                        raise ValueError('Unknown watch command')
                    hook['command'] = expected['hooks'][event][0]['hooks'][0]['command']
            except (KeyError, IndexError, TypeError, ValueError):
                raise ValueError('Existing watch configuration differs; preserved.') from None
            if old_data != expected:
                raise ValueError('Existing watch configuration differs; preserved.')
            return current.replace(existing, block.rstrip(), 1)
        return current
    merged = current + ('\n\n' if current else '') + block
    tomllib.loads(merged)
    return merged


def prepare(mode, location, bin_dir, binary, watch_path=None, codex_home=None):
    location = base.safe_path(location).resolve()
    bin_dir = base.safe_path(bin_dir).resolve()
    binary = actual_binary(binary)
    if not binary.is_file() or binary == bin_dir / "codex":
        raise ValueError("Need an existing actual Codex binary, not the wrapper itself.")
    config_dir = (base.safe_path(Path(codex_home).expanduser()) if codex_home else location / '.codex')
    if codex_home and mode != 'user':
        raise ValueError('--codex-home is only supported for user installation.')
    instructions = config_dir / 'AGENTS.md' if mode == 'user' else location / 'AGENTS.md'
    legacy_full = (f"{START}\n## chief 조직 — 모든 프로젝트 자동 참여\n"
        "당신(메인 세션)은 실장(chief)이다. 일반 작업은 별도 스킬 호출을 요구하지 않고 먼저 접수한다.\n"
        f"하네스 원천은 `{ROOT}`다. `{ROOT}/.agents/skills/chief/SKILL.md`와 "
        f"`{ROOT}/.agents/skills/chief/references/codex-runtime.md`, 원천의 chief 전체 절차를 읽는다.\n"
        "찰리·샘·리처드·그레이스, 팀 10개+서가팀 듀이, 모든 팀장·크루와 호칭을 유지한다.\n"
        "원천 74개 역할·69개 스킬을 다른 공용 역할로 합치거나 삭제하지 않는다.\n"
        "실제 작업 프로젝트의 AGENTS.md/CLAUDE.md와 사용자 권한을 보존한다. 하네스 원천을 작업 프로젝트로 오인하지 않는다.\n"
        f"실제 대상이 Git 프로젝트이면 `{shlex.quote(sys.executable)} {shlex.quote(str(ROOT / 'scripts/install.py'))} --target <실제 루트>`로 "
        "자동 구성한다. 명시 호출·프로젝트별 별도 설정을 사용자에게 요구하지 않는다.\n"
        "현재 세션에서 새 역할 발견이 안 되면 각 원천 역할 전체 지시를 실제 자식에게 전달하고 대체 실행을 보고한다. "
        "역할 발견·네이티브 실행·독립 검증을 수행하지 않았으면 수행한 것처럼 보고하지 않는다.\n"
        "기존 체크아웃을 사용하고 사용자 요청 없이 worktree를 만들지 않는다.\n"
        "Codex 메인의 샘 외주는 로컬 Claude MAX 기존 로그인으로 수행한다. API 키와 API 과금을 자동 추가하지 않는다.\n"
        f"{END}\n")
    text = (f'{START}\n## chief 조직 — 모든 프로젝트 자동 참여\n'
        '실장(chief)으로 일반 작업을 별도 스킬 호출을 요구하지 않고 접수한다.\n'
        f'정본은 `{ROOT}`. 먼저 `{ROOT}/.agents/skills/chief/SKILL.md`와 '
        f'`{ROOT}/.agents/skills/chief/references/codex-core.md`를 읽는다.\n'
        '원천 74개 역할·69개 스킬, 찰리·샘·리처드·그레이스와 11개 팀을 보존한다. '
        '필요한 원천 역할·스킬은 전체 읽되 지식 문서는 검색 후 관련 절만 읽는다.\n'
        '기존 체크아웃·사용자 설정을 보존한다. 사용자 요청 없이 worktree를 만들지 않는다.\n'
        f'Git 프로젝트는 `{shlex.quote(sys.executable)} {shlex.quote(str(ROOT / "scripts/install.py"))} --target <실제 루트>`로 구성한다. '
        '원천 체크아웃 자체에는 재설치하지 않는다. 코드의 위험도·검증 레인·상한은 codex-core 계약을 따른다.\n'
        '샘은 로컬 Claude MAX 기존 로그인. API 키·과금 추가 금지. 실제 실행과 미검증을 구분한다.\n'
        f'{END}\n')
    legacy_core = text
    behavior = ('모든 진행·답변·에이전트 브리프는 한국어로 쓴다. 식별자·명령·경로·인용 로그는 원문을 유지한다.\n'
        '접수→등급 판단→실제 담당 배정→실행·인계→검증→보고를 따른다. 배정·소환·인계·검증·대기·종료마다\n'
        '도구 호출 직전 진행 메시지에 `▶ <호칭>(<시스템 이름>) · <단계> · <하는 일>`을 표시한다.\n'
        '위임 불가·직접 대체·미실행을 밝히고, 실제 자식 ID·반환 근거 없이 팀 수행·검증 완료로 쓰지 않는다.\n')
    text = text.replace('실장(chief)으로 일반 작업을 별도 스킬 호출을 요구하지 않고 접수한다.\n',
                        '실장(chief)으로 일반 작업을 별도 스킬 호출을 요구하지 않고 접수한다.\n' + behavior, 1)
    old = (base.existing_bytes(instructions) or b"").decode()
    legacy_text = legacy_full.replace("원천 74개 역할", "원천 63개 역할").replace(
        f"실제 대상이 Git 프로젝트이면 `{shlex.quote(sys.executable)} {shlex.quote(str(ROOT / 'scripts/install.py'))} --target <실제 루트>`로 ",
        f"실제 대상이 Git 프로젝트이고 조직 파일이 아직 없으면 `python3 {ROOT}/scripts/install.py --target <실제 루트>`로 ")
    previous_text = text
    text = text.replace('원천 74개 역할·69개 스킬', '원천 75개 역할·70개 스킬').replace('찰리·샘·리처드·그레이스', '찰리·다리오·리처드·그레이스').replace('샘은 로컬 Claude MAX 기존 로그인.', 'Codex 외주실장 다리오는 Claude MAX 기존 로그인, Claude 메인의 샘은 Codex다.')
    payload = {instructions: merge(old, text, (previous_text.rstrip(), legacy_full.rstrip(), legacy_text.rstrip(), legacy_core.rstrip(),
                                               legacy_core.replace('원천 74개 역할', '원천 63개 역할').rstrip(),
                                               previous_text.replace('원천 74개 역할', '원천 63개 역할').rstrip())).encode()}
    launcher = bin_dir / "codex"
    legacy = ("#!/usr/bin/env python3\nimport os, sys\n"
               f"os.execv(sys.executable, [sys.executable, {str(ROOT / 'scripts/launch_codex.py')!r}, "
               f"{str(binary)!r}, *sys.argv[1:]])\n").encode()
    # macOS may keep /usr/bin/python3 at 3.9 even when installed via Python 3.12.
    # Pin the installing interpreter; shell quoting also handles paths with spaces.
    content = ("#!/bin/sh\nexec " + ' '.join(shlex.quote(p) for p in
               (sys.executable, str(ROOT / 'scripts/launch_codex.py'), str(binary))) + ' "$@"\n').encode()
    prior = base.existing_bytes(launcher)
    if prior is not None and prior not in (content, legacy):
        if not managed_launcher(launcher):
            raise ValueError(f"Existing command preserved: {launcher}")
    payload[launcher] = content
    config = base.safe_path(watch_path) if watch_path else config_dir / 'config.toml'
    payload[config] = watch_config((base.existing_bytes(config) or b"").decode()).encode()
    if mode == "user":
        # Stable user skill links keep the full source tree available across projects.
        links = {location / ".agents/skills" / p.name: p for p in (ROOT / ".agents/skills").iterdir()
                 if p.is_dir() and (p / "SKILL.md").is_file()}
        for dst, src in links.items():
            base.safe_path(dst.parent)
            if dst.is_symlink():
                if dst.resolve() != src.resolve():
                    raise ValueError(f"Existing skill link preserved: {dst}")
            elif dst.exists():
                raise ValueError(f"Existing user skill preserved: {dst}")
    else:
        links = {}
    return payload, links


def install(mode, location, bin_dir, binary, dry_run=False, watch_path=None, codex_home=None):
    payload, links = prepare(mode, location, bin_dir, binary, watch_path, codex_home)
    if dry_run:
        return base.apply_files(payload, dry_run=True) + [p for p in links if not p.is_symlink()]
    # 모든 충돌을 확인한 뒤 기존 변경 대상만 내용 해시별 백업한다. 인증 파일은 읽지 않는다.
    base.apply_files(payload, dry_run=True)
    backups = {}
    for path, data in payload.items():
        prior = base.existing_bytes(path)
        if prior is not None and prior != data:
            digest = hashlib.sha256(prior).hexdigest()
            key = hashlib.sha256(str(path).encode()).hexdigest()[:16]
            backup = base.safe_path(Path(location) / '.local/share/ju-harness/backups' / digest / key / path.name)
            existing = base.existing_bytes(backup)
            if existing is not None and existing != prior:
                raise ValueError(f'Backup conflict, preserved: {backup}')
            backups[backup] = prior
    base.apply_files(backups)
    for path in backups:
        path.chmod(0o600)
    changed = base.apply_files(payload)
    (bin_dir / "codex").chmod(0o755)
    for dst, src in links.items():
        if not dst.is_symlink():
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.symlink_to(src, target_is_directory=True)
            changed.append(dst)
    return changed


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode", choices=["user", "ancestor"], default="user")
    p.add_argument("--location", type=Path, default=Path.home())
    p.add_argument("--bin-dir", type=Path)
    p.add_argument("--codex", type=Path)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--watch-config", type=Path, help="Save a separate hook configuration when the active config is read-only; does not activate it.")
    p.add_argument('--codex-home', type=Path, help='사용자 지정 Codex 설정 폴더. 기본은 사용자 설치 시 기존 CODEX_HOME 또는 --location/.codex.')
    args = p.parse_args()
    directory = args.bin_dir or args.location / ".local/share/ju-harness/bin"
    try:
        binary = actual_binary(args.codex) if args.codex else find_binary(args.location)
        config_dir = args.codex_home
        if config_dir is None and args.mode == 'user' and args.location == Path.home() and os.environ.get('CODEX_HOME'):
            config_dir = Path(os.environ['CODEX_HOME'])
        changed = install(args.mode, args.location, directory, binary, args.dry_run, args.watch_config, config_dir)
        print(f"{len(changed)} paths {'planned' if args.dry_run else 'changed'}")
        if args.watch_config:
            print(f"Watch configuration saved separately: {args.watch_config}; NOT ACTIVE until loaded through supported Codex configuration.")
        else:
            print("Watch hooks registered. Check /hooks in Codex and approve their trust if requested; trust is never bypassed.")
        print(f"Put {directory} before the actual Codex binary in PATH once; then use codex normally.")
        return 0
    except (ValueError, OSError) as exc:
        print(f"Global setup incomplete: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
