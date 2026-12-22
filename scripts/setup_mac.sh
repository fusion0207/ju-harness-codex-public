#!/usr/bin/env bash
# 기존 Mac 체크아웃에서 검사 → 설치 미리보기 → 백업 설치 → 진단. Git 변경·로그인·모델 호출 없음.
set -euo pipefail
if [ "$(uname -s)" != Darwin ]; then
  echo '이 스크립트는 Mac에서 실행하세요. 클라우드에서는 Python 테스트로 설치 보존 동작을 검증합니다.' >&2
  exit 2
fi
cd "$(cd "$(dirname "$0")/.." && pwd)"
ju_location="$HOME"
ju_bin=""
ju_config=""
ju_dry_run=0
ju_install_args=(--mode user)
while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) ju_dry_run=1; shift ;;
    --location|--bin-dir|--codex-home|--codex|--watch-config)
      [ "$#" -ge 2 ] || { echo "$1 값이 필요합니다." >&2; exit 2; }
      case "$1" in
        --location) ju_location="$2" ;;
        --bin-dir) ju_bin="$2" ;;
        --codex-home) ju_config="$2" ;;
      esac
      ju_install_args+=("$1" "$2"); shift 2 ;;
    *) echo "지원하지 않는 설치 옵션: $1" >&2; exit 2 ;;
  esac
done
[ -n "$ju_bin" ] || ju_bin="$ju_location/.local/share/ju-harness/bin"
if [ -z "$ju_config" ]; then
  if [ "$ju_location" = "$HOME" ] && [ -n "${CODEX_HOME:-}" ]; then
    ju_config="$CODEX_HOME"
  else
    ju_config="$ju_location/.codex"
  fi
fi
ju_python=""
for candidate in python3.13 python3.12 python3.11 python3; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys,tomllib; assert sys.version_info >= (3,11)' 2>/dev/null; then
    ju_python="$(command -v "$candidate")"
    break
  fi
done
if [ -z "$ju_python" ]; then
  echo 'Python 3.11+ 필요: brew install python@3.12 후 해당 bin 경로를 PATH에 추가하세요.' >&2
  exit 2
fi
ju_bin="$("$ju_python" -c 'from pathlib import Path; import sys; print(Path(sys.argv[1]).expanduser().resolve())' "$ju_bin")"
# Mac의 /var·/tmp는 심볼릭 링크다. 검사 임시 폴더만 실제 경로로 선택하고 사용자 경로 보호는 유지한다.
ju_tmpdir="$(cd "${TMPDIR:-/tmp}" && pwd -P)"
TMPDIR="$ju_tmpdir" "$ju_python" -m unittest discover -s tests -v
"$ju_python" scripts/sync_organization.py --check
"$ju_python" .agents/skills/harness/scripts/validate.py --project .
# ZIP에는 Git 메타데이터가 없고 상위 폴더는 다른 프로젝트일 수 있다.
if [ -e .git ]; then
  git diff --check
fi
"$ju_python" scripts/install_global.py --dry-run "${ju_install_args[@]}"
if [ "$ju_dry_run" -eq 1 ]; then
  echo '검사와 설치 미리보기 완료. 사용자 전역 설정은 적용하지 않았습니다.'
  exit 0
fi
"$ju_python" scripts/install_global.py "${ju_install_args[@]}"
export PATH="$ju_bin:$PATH"
"$ju_bin/codex" --version
"$ju_python" scripts/doctor.py --project "$PWD" --codex-home "$ju_config"
echo '설치 완료. PATH를 사용하는 셸 시작 파일에도 등록하고 새 Codex 세션의 /hooks에서 신뢰·활성을 확인하세요.'
