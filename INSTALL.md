# GitHub 주소로 Codex에 설치 맡기기
> **무슨 문서** 현재 프로젝트 한 곳에 하네스와 검증 루프를 연결하는 방법<br>
> **보면 알 수 있는 것** Codex에 붙여 넣을 요청, 수동 설치 명령, 설치 후 확인 순서<br>
> **언제 보나** 첫 설치와 업데이트 · **상태** 현행 · **갱신** 2026-12-22

## 1. 작업할 프로젝트에서 Codex 열기

하네스를 적용할 기존 Git 프로젝트를 열고 새 대화에서 아래 요청을 보냅니다. GitHub를 읽고 터미널 명령을 실행할 수 있는 Codex 환경이 필요합니다. URL만 열람하는 채팅에서는 파일이 설치되지 않습니다.

```text
https://github.com/fusion0207/ju-harness-codex-public.git 의 main을 참고해
지금 열어 둔 Git 프로젝트 한 곳에 동일한 Codex 하네스와 검증 루프를 설치해 줘.
해당 저장소 INSTALL.md를 읽어. 대상 루트·기존 지침·설치 이력을 확인하고
하네스는 대상 밖의 별도 폴더에서 받아 커밋을 확인해 줘.
설치기와 변경 범위를 검토하고 --dry-run 후 충돌이 없으면 적용해 줘.
기존 코드, 프로젝트 규칙, 모델과 권한은 보존해. 전역 설치·외부 검토·커밋·푸시는 하지 마.
실장은 하루, 나는 팀장님으로 불러 줘.
설치 후 재설치 미리보기, 호칭 조회, 위험도 예시를 실행하고 새 세션에서 확인할 점을 알려 줘.
```

호칭은 원하는 이름으로 바꿉니다. 기존 호칭을 유지하려면 호칭 문장을 지웁니다. 업데이트할 때도 같은 방법으로 요청할 수 있습니다.

## 2. 설치를 수행하는 Codex가 따를 절차

1. **대상을 먼저 확정합니다.** 작업 중인 프로젝트에서 `git rev-parse --show-toplevel`과 `git status --short --branch`를 확인합니다. 대상과 하네스가 같은 디렉터리라면 자기 자신에 설치하지 않습니다. 다른 하네스 계열이나 사용자 편집본이 이미 있으면 차이를 먼저 조사합니다.
2. **배포본을 확인합니다.** 이 파일이 있는 하네스의 GitHub 주소를 사용합니다. 설치할 하네스의 `main`을 대상 밖에 받고 커밋 SHA를 기록합니다. 기존 하네스 폴더가 있다면 원격과 로컬 변경을 확인하고 재사용합니다.
3. **파일과 영향 범위를 검토합니다.** `scripts/install.py`, `scripts/bootstrap_upstream.py`, `scripts/persona.py`와 관리 구역을 확인합니다. 프로젝트 파일에 대한 요청을 외부 전송·전역 설정 변경·배포 승인으로 확대하지 않습니다. `.codex/ju-source/` 안의 Claude 설치 스크립트를 실행하지 않습니다.
4. **미리보기 후 적용합니다.** 기존 `AGENTS.md`와 `CLAUDE.md`, `.harness/team-refs/`, 사용자 설정을 보존합니다. 충돌 시 자동 삭제·초기화 없이 경로와 이유를 보고합니다.
5. **설치와 실행을 구분해 보고합니다.** 변경 수와 재실행 결과, 호칭과 위험도 예시, 새 세션에서만 확인 가능한 사항을 나눕니다. 준비되지 않은 외부 검토를 통과로 기록하지 않습니다.

## 3. 직접 설치할 때

macOS·Linux의 Bash, Git, Python 3.11 이상과 Codex CLI를 사용합니다. **대상 프로젝트 안**에서 아래 블록을 순서대로 실행합니다. 예시는 새 하네스 폴더를 사용합니다.

```bash
PROJECT=$(git rev-parse --show-toplevel) &&
HARNESS="$HOME/ju-harness-codex-public" &&
git clone https://github.com/fusion0207/ju-harness-codex-public.git "$HARNESS" &&
git -C "$HARNESS" rev-parse HEAD &&
python3 "$HARNESS/scripts/install.py" --target "$PROJECT" --dry-run
```

폴더가 이미 있으면 다시 복제하지 말고 `HARNESS`에 기존 경로를 지정합니다. 다른 버전이 필요하면 하네스의 작업 상태를 확인한 뒤 `main`에서 `git pull --ff-only origin main`으로 갱신합니다. 미리보기가 성공하고 변경 범위를 확인했을 때만 아래 명령을 실행합니다.

```bash
python3 "$HARNESS/scripts/install.py" --target "$PROJECT" \
  --lead-name "하루" --user-title "팀장님" &&
python3 "$HARNESS/scripts/install.py" --target "$PROJECT" --dry-run
```

새 설치에서 호칭 옵션을 빼면 배포본 기본값이 적용됩니다. 재설치에서 옵션을 빼면 기존 설정을 유지합니다. `0 files planned`는 파일 구성이 일치한다는 뜻입니다.

## 4. 확인 후 새 세션 열기

```bash
cd "$PROJECT"
TOOLS=.agents/skills/ju-orchestrator/scripts
python3 "$TOOLS/persona.py"
python3 "$TOOLS/risk_tier.py" --repo . README.md src/search.ts src/auth/login.ts
git status --short
```

예시의 기본 위험도는 문서 T0, 일반 코드 T1, 인증 T2c입니다. 프로젝트별 규칙이 있으면 결과가 달라집니다. `codex -C "$PROJECT"`로 새 세션을 열고 다음과 같이 확인합니다.

> 지금 적용되는 실장 이름과 내 호칭으로 답해 줘. 에반과 밥이 어떤 역할인지, 로그인 권한 수정 시 어떤 검증을 거치는지 설명해 줘. 파일은 바꾸지 마.

- [호칭 변경과 초기화](docs/PERSONA.md) · [검증 루프 실습](docs/LOOP.md)
- [충돌과 인계](docs/OPERATIONS.md) · [여러 프로젝트용 Mac 전역 설치](docs/MAC_UPDATE.md)
