# Claude Code 하네스를 Codex로 이식한 방식
> **무슨 문서** Codex 실행 구조와 원천 대응표<br>
> **보면 알 수 있는 것** 어떤 파일이 접수·배정·검토를 담당하는지<br>
> **언제 보나** 동작을 이해하거나 하네스를 수정할 때 · **상태** 현행 · **갱신** 2026-12-22

Claude Code에서 사용하던 역할별 업무 절차와 검증 기준을 가져오고, Codex가 직접 읽는 파일과 실행 도구로 연결했습니다. 사용자는 작업할 저장소에서 Codex를 실행합니다. Claude Code는 다른 엔진의 독립 검토가 필요할 때 별도로 호출합니다.

[팀장과 크루](ORGANIZATION.md) · [호칭 설정](PERSONA.md) · [기능별 이식 현황](PARITY.md) · [검증 루프](LOOP.md)

## 실행 경로

| 기능 | Codex가 사용하는 파일 | 동작 |
|---|---|---|
| 요청 접수 | `AGENTS.md` → `.agents/skills/chief/SKILL.md` | 목표, 작업 범위, 검사 기준을 먼저 확인 |
| 역할과 권한 | `.codex/agents/*.toml` · `.codex/config.toml` | 역할 지침과 읽기·쓰기 범위를 설정하고 사용자의 모델·권한 설정을 존중 |
| 스킬 | `.agents/skills/<이름>/SKILL.md` | 팀별 절차와 프로젝트의 팀 자료 연결 |
| 문맥 관리 | `kb_search.py` · `handoff.py` | 필요한 지식 문서를 찾고 커밋에 연결된 인계 자료를 전달 |
| 품질 관리 | `risk_tier.py` · `loop.py` | 변경 위험도, 검토 횟수, 반복되는 결함과 중단 이유를 추적 |
| 독립 검토 | `cross_claude.py` · `cross_codex.py` | Codex에서 Claude Code로 가면 다리오, 반대 방향은 샘 |

설치기는 기존 값이 없을 때 에이전트 활성화 설정과 동시 실행 기본값 3을 추가합니다. 실제 병렬 실행 수는 해당 Codex 버전과 세션 권한에 따라 달라집니다. 실행한 하위 역할과 결과를 확인할 수 없다면 직접 처리한 범위를 보고합니다.

핵심 지침과 상세 호환 규칙은 `.agents/skills/chief/references/codex-core.md`와 `codex-runtime.md`에 있습니다. 기존 체크아웃에서 작업하고 관련 지식은 검색해 필요한 부분부터 읽습니다. 독립 검토에는 작업자의 결론을 제외하고 해당 변경의 증거만 전달합니다.

## 유지보수자가 확인할 파일

- **원문** — [ju-harness-public 445db74](https://github.com/fusion0207/ju-harness-public/tree/445db74ac47d38a2ff102d32d8ef0bfc2e6805da)의 486개 파일을 `.codex/ju-source/`에 보관합니다. 추적 파일을 보존하기 위해 원문의 `.gitignore`는 `GITIGNORE.source.txt`로 저장합니다.
- **대응표** — `.codex/organization.json`에 파일 해시, 원천 역할 75개, 스킬 70개, 팀 11개, 검토 방향을 기록합니다. Codex 역할 91개는 원천 역할 75개, 팀 진입 역할 11개, 구축 보조 역할 5개로 구성됩니다. 동시에 91개를 실행하는 설정은 아닙니다.
- **생성기** — `scripts/sync_organization.py`가 원문과 Codex 지침으로 역할과 스킬 진입점을 만듭니다. 생성 파일을 직접 편집하면 다음 동기화에서 사라질 수 있습니다.
- **실행 범위** — 원천에 담긴 Claude 모델 이름, 셸 훅, 워크플로는 보관 자료입니다. 프로젝트 설치는 이를 자동 실행하지 않습니다. 전역 설치의 `watch.py`만 별도 등록하며 신뢰와 실제 동작은 따로 확인합니다.

하네스 루트에서 다음 세 검사를 실행합니다. 생성 결과와 구조가 맞는지, 설치·검증 동작이 유지되는지 확인합니다. 실제 앱의 테스트와 CLI 인증은 별도로 확인하세요.

```bash
python3 scripts/sync_organization.py --check &&
python3 .agents/skills/harness/scripts/validate.py --project . &&
python3 -m unittest discover -s tests
```

## 외부 코드 고지

`harness` 스킬, 보조 역할 5개, 기본 설정과 `bootstrap_upstream.py`는 [revfactory/codex-harness](https://github.com/revfactory/codex-harness/tree/80f8217b5b6d3f220a31f05f9c0adaf09dac40f4)를 바탕으로 합니다. Apache 2.0 원문과 고지는 `licenses/`에 있습니다. Claude 하네스와 포함된 외부 자료는 `.codex/ju-source/LICENSE`와 `.codex/ju-source/THIRD_PARTY_NOTICES.md`에서 각각 확인하세요.
