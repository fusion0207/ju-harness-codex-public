# 기존 Mac 체크아웃 업데이트
> **무슨 문서** Mac에서 Codex 하네스를 안전하게 갱신하는 절차.
> **보면 알 수 있는 것** 설정 보존, 설치 명령과 실제 검증 범위.
> **언제 보나** 설치·갱신·운영 시 · **상태** 현행 · **갱신** 2026-11-07

원천 `fusion0207/ju-harness-public`의 `445db74ac47d38a2ff102d32d8ef0bfc2e6805da`를 반영한다.
원천 486개 파일·역할 75개·스킬 70개를 보존하고 Codex 실행·설정만 어댑터로 처리한다.
기존 체크아웃을 사용한다. 새 clone·worktree·reset·clean·API 로그인은 필요하지 않다.

## 변경 파일 가져오기

배포 기준은 GitHub의 `main` 브랜치다. 기존 체크아웃에서 최신 `main`을 가져온다.
아래 예의 체크아웃 경로는 실제 기존 경로로 맞춘다. 먼저 `git status`로 사용자 수정과
현재 브랜치를 확인한다. Git이 충돌이나 분기 이력 때문에 중단하면 자동 초기화하지 말고
기존 수정·커밋을 보존하면서 병합한다.

```bash
cd "/path/to/checkout"
git status --short --branch
git fetch origin main &&
git switch main &&
git merge --ff-only origin/main &&
bash scripts/setup_mac.sh
```

전달용 `codex/harness-loop-token-update` 브랜치의 수정도 `main`에 포함한다.
Downloads의 패치 파일은 필요하지 않다. `reset --hard`나 강제 덮어쓰기로 맞추지 않는다.
이미 같은 수정본을 설치·검증했다면 Git 동기화만으로 배포 이력을 맞출 수 있다.
코드가 바뀌었거나 설치 상태를 다시 확인하려면 setup 스크립트를 실행한다.

Python 3.11+와 기존 실제 Codex CLI가 필요하다. Python이 없으면 Homebrew로 준비한다.
Mac 기본 Python이 구버전이면 아래처럼 Homebrew 경로를 현재 셸에 추가한다.

```bash
brew install python@3.12
export PATH="$(brew --prefix python@3.12)/bin:$PATH"
bash scripts/setup_mac.sh
```

## 설치·검증 동작

`setup_mac.sh`는 전체 Python 회귀 검사·원천 동기 검사·구조 검사를 먼저 수행한다.
그다음 전역 설치를 미리보기→적용하고 실제 CLI 버전·안전한 doctor 진단을 실행한다.
모델 호출·Git 커밋/푸시·로그인·신뢰 승인을 자동 실행하지 않는다.

적용 전에 검사와 설치 미리보기만 하려면 `bash scripts/setup_mac.sh --dry-run`을 쓴다.
이 모드에서는 전역 지침·실행기·스킬 링크를 설치하지 않는다. 사용자 지정 `--location`,
`--bin-dir`, `--codex-home`, `--codex`, `--watch-config` 경로를 지원하며 진단에도 같은
설정 폴더를 사용한다. Mac의 `/tmp`·`/var` 링크는 검사 임시 폴더의 실제 경로 선택으로
처리하고, 사용자 설정 경로의 심볼릭 링크 보호는 그대로 유지한다.

이전 배포본을 비교하는 회귀 검사에는 Git 이력이 필요하다. 얕은 체크아웃이라 이력이
없으면 기존 체크아웃에서 `git fetch --unshallow origin`으로 가져온 뒤 다시 실행한다.
일반 체크아웃이면 `git fetch origin`으로 이력을 갱신한다. 이 명령들은 작업 파일을 초기화하지 않는다.

원천의 `scripts/codex-setup.sh`는 Claude 메인에서 샘(Codex CLI)을 준비하는 스크립트다.
그대로 실행하면 CLI 버전·CODEX_HOME·셸 시작 파일·인증 방식이 바뀔 수 있으므로
Codex 메인의 Mac 설치에서는 실행하지 않는다. 원천 파일은 Git blob 그대로 보존한다.

기본 전역 파일은 `~/.codex/AGENTS.md`, `~/.codex/config.toml`, `~/.agents/skills/` 링크,
`~/.local/share/ju-harness/bin/codex`다. 기존 `CODEX_HOME`이 있으면 지침·설정은 그 위치에
설치한다. 사용자 지정 폴더는 먼저 기존 셸의 `CODEX_HOME`을 유지한 채 실행한다.
실제 CLI를 대체하지 않고 실행기에서 원래 바이너리를 호출한다. Homebrew Python 경로가
바뀌었으면 알려진 생성 실행기·watch 명령의 인터프리터 경로만 갱신한다.

모델·effort·권한·프로필·MCP·features·기존 사용자 훅과 관리 블록 밖의 지침을 보존한다.
수정된 관리 블록·동일 이름 스킬 충돌은 쓰기 전에 중단한다. 변경 대상의 기존 지침·설정·
실행기는 `~/.local/share/ju-harness/backups/<내용 SHA256>/<경로 해시>/`에 먼저 백업한다.
인증 파일을 복사하거나 바꾸지 않는다. 소스 체크아웃 경로는 전역 링크가 참조하므로 유지한다.

새 셸에서도 실행기를 사용하도록 사용하는 셸의 시작 파일에 아래 PATH를 한 번 반영한다.
기존 PATH와 다른 설정은 유지한다. setup 스크립트는 셸 시작 파일을 자동 편집하지 않는다.

```bash
export PATH="$HOME/.local/share/ju-harness/bin:$PATH"
codex --version
```

`doctor.py`의 로그인 상태가 실패하면 검증은 미완료다. 실제 CLI에서 기존 ChatGPT 구독
로그인 상태를 확인한다. 토큰·인증 파일 내용을 출력하거나 API 로그인을 새로 추가하지 않는다.
watch 등록만으로 활성화·신뢰·실행이 확인되는 것은 아니다. 새 Codex 세션의 `/hooks`에서
클라이언트 정상 절차로 확인한다. 기존 `features.hooks=false` 등 사용자 선택도 그대로 유지한다.

## 새 실행 규칙

진행 안내는 매 요청의 접수→등급 판단→실제 담당 배정→실행·인계→검증→보고를 따라
한국어로 작성한다. 배정·소환·인계·검증·대기·종료마다 실장이 도구 호출 직전에
`▶ <호칭>(<시스템 이름>) · <단계> · <하는 일>`을 직접 표시한다. 위임 불가·직접 대체·
미실행은 그대로 밝히고, 팀을 실제로 실행하지 않았으면 팀 수행으로 보고하지 않는다.
이 최소 계약은 전역·프로젝트 진입 지침과 핵심 계약에 모두 명시한다.

기존 설치는 `bash scripts/setup_mac.sh`로 전역 지침을 갱신하고 새 Codex 세션에서 확인한다.
기존 프로젝트는 정상 자동 구성 시 알려진 이전 관리 블록과 파일만 갱신한다. 관리 블록
밖의 사용자 지침은 유지하고, 블록 안을 직접 수정한 경우 충돌로 중단한다. 저장소 파일·
설치 검사 통과는 실제 팀 위임·표시 동작의 증거가 아니다. 새 세션에 간단한 다단계 작업을
요청해 실제 담당자와 단계가 한국어로 표시되는지 확인한다. Codex 앱 자체의 도구 이름·
영문 원문 로그, 음성 모드의 시스템 표시 등 클라이언트 표시는 별도다.

상시 계약은 `.agents/skills/chief/references/codex-core.md`다. 상세 호환은 필요할 때만 읽는다.
원천 역할 본문과 호출한 스킬은 온전히 유지하고, 공통 지식은 검색 후 필요한 절만 읽는다.

```bash
python3 scripts/kb_search.py --harness "검증 회차"
python3 scripts/risk_tier.py --repo "$PWD" --json
```

위험도 판정은 범위 없이 실행하면 미커밋·미추적 변경을 포함한다. 커밋 범위는 명시한다.
잘못된 Git 범위·잘못된 위험도 규칙은 UNVERIFIED로 실패한다. staged·범위 SQL은 그 시점의
내용으로 파괴적 마이그레이션을 검사한다. 프로젝트 전용 규칙은 `.harness/risk-tiers.json`이다.

코드 T0는 배포 묶음 1회, T1/T2/T2c의 다른 엔진 검토는 최대 2회다. H0 M0과 필수 검사
통과가 필요하고 Low는 백로그다. 재검증은 직전 H/M+수정 diff, 회귀는 영향 범위 검사로 한다.
T2c는 추가 정밀 검증 1회·코드에는 최종 검증 없음. 비코드 민감 산출물의 정밀 검증→최종 검증은 유지한다.
정밀 검증의 일반 Medium·Low는 참고 사항이며 돈·권한·데이터 손실에 닿는 Medium은 High로 올린다.
Codex 메인의 다른 엔진은 기존 Claude MAX 로그인으로 실행하는 실제 별도 Claude 세션이다.
클라우드의 단위 검사와 가짜 CLI 검사는 실제 Mac 모델 호출·독립 게이트 성공을 뜻하지 않는다.
실행 예·장부·소요 기록은 `.agents/skills/ju-loop/SKILL.md`를 따른다.
