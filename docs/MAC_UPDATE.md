# Mac에서 여러 프로젝트에 자동 적용하기
> **무슨 문서** Mac 전역 설치와 업데이트 안내<br>
> **보면 알 수 있는 것** 실행기가 바꾸는 파일과 설치 확인 방법<br>
> **언제 보나** 여러 프로젝트에 자동 적용할 때 · **상태** 현행 · **갱신** 2026-12-22

한 저장소에만 적용하려면 README의 프로젝트 설치를 사용하세요. 전역 설치는 사용자 지침과 실행기를 구성하며 다른 Git 프로젝트에서도 Codex를 시작할 때 하네스 파일을 추가하거나 갱신할 수 있습니다.

## 설치 전 확인

Git, Python 3.11 이상, 로그인한 실제 Codex CLI가 필요합니다. 하네스 폴더는 설치 후에도 스킬 링크와 실행기가 참조하므로 계속 유지할 위치에 둡니다. Git으로 받았다면 현재 변경을 확인하고 `main`에서 `git pull --ff-only origin main`으로 갱신합니다.

하네스 루트에서 먼저 미리보기를 합니다.

```bash
python3 --version
codex --version
codex login status
bash scripts/setup_mac.sh --dry-run
```

스크립트는 macOS에서 회귀 테스트·동기화·구조 검사 후 설치 계획을 확인합니다. Python이 오래됐다면 Homebrew의 `python@3.12` 등 지원 버전을 준비하세요. 이전 배포본 검사에 필요한 이력이 없다는 안내를 받으면 얕은 Git 저장소인지 확인한 후 `git fetch --unshallow origin`을 사용합니다.

## 적용하고 확인하기

```bash
bash scripts/setup_mac.sh &&
export PATH="$HOME/.local/share/ju-harness/bin:$PATH"
command -v codex
codex --version
```

셸을 다시 열어도 적용하려면 사용 중인 셸 시작 파일에 위 `export PATH` 한 줄을 추가합니다. 설치기가 셸 시작 파일을 편집하지 않습니다. 실행기는 Git 프로젝트 루트를 찾고 설치 절차를 거쳐 기존 Codex CLI를 호출합니다. `--version`과 로그인 명령은 프로젝트 설치를 건너뜁니다.

| 기본 경로 | 바뀌는 내용 |
|---|---|
| `~/.codex/AGENTS.md` · `~/.codex/config.toml` | 관리 구역에 전역 지침과 Watch 훅 설정 추가 |
| `~/.agents/skills/` | 하네스 스킬 링크 |
| `~/.local/share/ju-harness/bin/codex` | 기존 Codex CLI를 호출하는 실행기 |
| `~/.local/share/ju-harness/backups/` | 갱신하는 기존 지침·설정·실행기의 해시별 백업 |

별도 `CODEX_HOME`을 사용한다면 그 설정을 유지하고 필요할 때 `--codex-home`을 명시합니다. 실제 CLI 위치는 `--codex`로 지정할 수 있습니다. 사용자 편집이나 같은 이름의 스킬 충돌이 있으면 기존 파일을 비교한 뒤 다시 진행합니다.

설치 후 대상 프로젝트에서 새 세션을 열어 `/hooks`로 등록과 신뢰 상태를 확인하고 실제 실행도 확인합니다. `python3 scripts/doctor.py --project "$PROJECT"`는 하네스 루트에서 실행하는 진단 명령입니다. CLI 로그인과 설정을 확인하며 실제 검토 호출이나 훅 동작을 증명하지는 않습니다.

실행기를 잠시 끄려면 셸의 PATH에서 추가한 디렉터리를 제외하고 `command -v codex`로 실제 CLI 경로를 확인합니다. 전역 지침·훅·프로젝트에 이미 설치된 파일은 그대로 유지됩니다.
