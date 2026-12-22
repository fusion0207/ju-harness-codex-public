# Codex 하네스와 검증 루프
> **무슨 문서** Claude Code의 작업 방식을 Codex에 맞춰 옮긴 하네스 설치 안내<br>
> **보면 알 수 있는 것** 프로젝트 연결, 첫 작업 요청, 검증 루프 설정 방법<br>
> **언제 보나** Codex 프로젝트에 처음 적용할 때 · **상태** 현행 · **갱신** 2026-12-22

**Codex가 프로젝트의 규칙을 읽고, 작업을 나누고, 수정 결과를 검증하는 과정을 표준화하는 도구 모음입니다.** Claude Code에서 운영하던 하네스를 Codex의 `AGENTS.md`, 프로젝트 스킬, 역할별 에이전트 설정에 맞춰 이식했습니다.

예를 들어 “검색 조건을 초기화해도 결과가 남는 버그를 고쳐 줘”라고 요청하면 다음 순서로 일하도록 Codex에 지침을 제공합니다.

1. 프로젝트에서 재현 방법과 테스트 명령을 찾고 성공 조건을 정합니다.
2. 필요한 경우 구현과 검토를 다른 역할에 맡깁니다. 실제로 실행한 작업만 보고합니다.
3. 변경한 파일의 위험도에 맞춰 검사합니다. 검토에서 문제를 찾으면 해당 문제를 수정하고 변경분을 다시 확인합니다.
4. 검사 통과, 반복되는 결함, 검토 횟수 소진, 미검증 중 어떤 이유로 멈췄는지 남깁니다.

[처음 설치하기](#처음-설치하기) · [루프 설정과 실습](docs/LOOP.md) · [사용 예시와 문제 해결](docs/OPERATIONS.md) · [Codex 이식 구조](docs/DESIGN.md)

## 무엇이 필요한가요?

| 사용 범위 | 준비물 |
|---|---|
| Codex 작업 지침, 역할, 로컬 테스트와 루프 기록 | 로그인한 Codex CLI, Git, Python 3.11 이상, 기존 Git 프로젝트 |
| 다른 엔진의 독립 검토 | 별도 로그인한 Claude Code CLI와 검토할 자료 |
| 여러 프로젝트에 자동 적용 | 선택 사항인 [Mac 전역 설정](docs/MAC_UPDATE.md) |

아래 명령은 macOS·Linux의 Bash 기준입니다. Codex만으로도 설치와 개발, 위험도 판정, 루프 실습을 할 수 있습니다. Claude Code를 사용할 수 없으면 필수 교차검증은 `UNVERIFIED`로 남습니다. 설치만으로 외부 모델을 호출하거나 API 키를 등록하지 않습니다.

## 처음 설치하기

**1. 하네스를 받고 대상을 확인합니다.** 작업할 프로젝트와 하네스를 서로 다른 폴더에 둡니다. 처음에는 연습용 저장소를 권장합니다. `PROJECT`를 본인의 프로젝트 경로로 바꾸세요.

```bash
git clone https://github.com/fusion0207/ju-harness-codex-public.git
cd ju-harness-codex-public
PROJECT="$HOME/code/my-project"
python3 --version
codex --version
git -C "$PROJECT" status --short --branch
python3 scripts/install.py --target "$PROJECT" --dry-run
```

**2. 대상 프로젝트에 적용합니다.** 기존 지침에 관리 구역을 추가하고 `.agents/skills/`와 `.codex/`에 스킬·역할·공통 자료를 복사합니다. `.gitignore`에는 로컬 작업 기록 경로가 추가됩니다. 수백 개의 파일이 생기므로 커밋 전에 변경 목록을 확인하세요.

```bash
python3 scripts/install.py --target "$PROJECT" &&
python3 scripts/install.py --target "$PROJECT" --dry-run &&
git -C "$PROJECT" status --short
```

두 번째 명령에서 `0 files planned`가 나오면 설치가 일치합니다. `Conflict, preserved`가 나오면 [충돌 해결](docs/OPERATIONS.md)을 먼저 확인하세요.

**3. 새 Codex 세션을 엽니다.**

```bash
codex -C "$PROJECT"
```

첫 요청은 파일을 바꾸지 않는 점검으로 시작해 보세요.

> 이 프로젝트의 AGENTS.md와 설치된 스킬을 읽어 줘. 파일은 변경하지 말고, 버그 수정에 쓸 역할과 실제 테스트 명령, 재검증을 멈출 조건을 근거 파일과 함께 알려 줘.

답변에서 `chief`가 작업을 접수하는 방식, `ju-loop`의 중단 조건, **내 프로젝트에 실제로 존재하는 검사 명령**을 확인합니다. 하위 에이전트 실행 여부는 Codex 버전·권한·프로젝트 신뢰 설정에 따라 달라집니다.

## 검증 루프 설정하기

프로젝트 루트에서 아래 명령으로 파일별 기본 위험도를 미리 확인할 수 있습니다. 예시 경로를 입력으로만 사용하므로 해당 파일을 만들 필요가 없습니다.

```bash
cd "$PROJECT"
TOOLS=.agents/skills/ju-orchestrator/scripts
python3 "$TOOLS/risk_tier.py" --repo . README.md src/search.ts src/auth/login.ts
```

문서는 `T0`, 일반 검색 코드는 `T1`, 인증 경로는 `T2c`로 분류됩니다. 묶음에는 가장 높은 위험도를 적용합니다. 프로젝트별 기본값이 있으면 결과가 달라질 수 있습니다.

| 하고 싶은 일 | 설정할 곳 |
|---|---|
| 특정 경로에 더 엄격한 검토 적용 | 프로젝트의 `.harness/risk-tiers.json` |
| 테스트 명령과 완료 기준 지정 | 프로젝트의 `AGENTS.md` |
| 팀별 업무 규칙 제공 | 프로젝트의 `.harness/team-refs/<팀>.md` |
| 수정 횟수와 남은 지적 확인 | `ju-loop`와 `.harness/loops/`의 작업별 기록 |

[검증 루프 실습](docs/LOOP.md)에서 외부 모델 호출 없이 수정 요청부터 완료 판정까지 재현할 수 있습니다. `loop.py`는 입력받은 검토 결과와 검사 상태로 다음 단계를 판정합니다. 테스트 실행과 코드 수정은 Codex 또는 작업자가 맡습니다.

## Claude Code에서 무엇이 바뀌었나요?

- **작업의 중심은 Codex입니다.** 메인 세션이 `AGENTS.md`로 접수하고, `.agents/skills/`에서 절차를 읽고, `.codex/agents/`의 역할을 사용합니다. 모델과 권한은 Codex 환경의 설정을 따릅니다.
- **검증은 변경 범위에 맞춥니다.** 일반 코드의 독립 검토는 최대 2회입니다. 같은 결함이 반복되거나 진전이 없으면 중단하고 원인을 보고합니다.
- **외부 검토의 방향을 구분합니다.** Codex에서 Claude Code를 호출할 때는 다리오, Claude Code에서 Codex를 호출할 때는 샘입니다. 별도 검토 도구는 선별한 자료를 전달합니다.
- **Claude 전용 훅은 자동 실행되지 않습니다.** `.codex/ju-source/`는 역할과 규칙을 대조하는 원문입니다. 설치와 업데이트는 이 저장소 최상위 `scripts/`의 명령을 사용하세요.

## 라이선스

이 프로젝트에서 새로 작성한 코드는 [MIT 라이선스](LICENSE)를 따릅니다. 외부에서 가져온 파일과 수정본에는 원본의 라이선스 조건이 계속 적용됩니다.

- Claude 하네스의 [MIT 라이선스](.codex/ju-source/LICENSE)와 [외부 자료별 고지](.codex/ju-source/THIRD_PARTY_NOTICES.md)
- revfactory 기반 Codex 도구의 [Apache License 2.0](licenses/codex-harness-LICENSE), [NOTICE](licenses/codex-harness-NOTICE), [적용 범위](docs/DESIGN.md#외부-코드-고지)
