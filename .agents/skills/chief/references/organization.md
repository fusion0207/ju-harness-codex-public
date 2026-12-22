# 조직 호칭
> **무슨 문서** Codex·Claude 양방향 조직 호칭 대응표.
> **보면 알 수 있는 것** 샘과 다리오의 호출 방향 및 팀별 호칭.
> **언제 보나** 설치·갱신·운영 시 · **상태** 현행 · **갱신** 2026-11-07

시스템 이름(스킬·역할 파일·훅·트레이스)은 그대로 두고, 사람이 부르고 읽기 쉽도록 호칭을 얹는다.
보고서·편성표에는 `호칭(시스템 이름)` 으로 병기한다. 예: "데이비드(campaign-team)".

| 자리 | 한글 | 영문 | 모티프 | 시스템 이름 |
|---|---|---|---|---|
| 실장 | 실장 | Chief | — | `chief` |
| 전략실장 | 찰리 | Charlie | 찰리 멍거 — 반대편에서 짚는 조언자 | `chief-strategist` |
| Codex 메인의 외주실장 | 다리오 | Dario | 다리오 아모데이 — Anthropic | `chief-external` → Claude (`cross_claude.py`) |
| Claude 메인의 외주실장 | 샘 | Sam | 샘 올트먼 — OpenAI | Codex (`call-codex.py`) |
| 리서치팀 | 가트너 | Gartner | 가트너(조사·리서치 기업) | `research-team` |
| 웹개발팀 | 에반 | Evan | 에반 유 — Vue·Vite | `webdev-pipeline` |
| 감사팀 | 밥 | Bob | 로버트 C. 마틴("엉클 밥") — 클린 코드 | `audit-team` |
| 데이터팀 | 랄프 | Ralph | 랄프 킴볼 — 데이터 웨어하우스 설계 | `datapipe-team` |
| 캠페인팀 | 데이비드 | David | 데이비드 오길비 — 광고 | `campaign-team` |
| 전략팀 | 마이클 | Michael | 마이클 포터 — 경쟁전략 | `strategy-team` |
| 디자인팀 | 조니 | Jony | 조너선 아이브 | `design-team` |
| 유튜브팀 | 지미 | Jimmy | 지미 도널드슨(MrBeast) | `youtube-team` |
| 원가팀 | 월튼 | Walton | 샘 월튼 — 원가 집착 | `cost-team` |
| 운영팀 | 토니 | Tony | 토니 셰이 — 고객 응대 | `ops-team` |
| 서가팀 | 듀이 | Dewey | 멜빌 듀이 — 도서 분류법(서가에서 맞는 설계도를 꺼낸다) | `lib-team` |
| 정밀 검증 | 리처드 | Richard | 리처드 파인만 — 원리부터 검증 | `chief-verifier-detail` |
| 최종 검증 | 그레이스 | Grace | 그레이스 호퍼 — 버그를 처음 기록 | `chief-verifier-final` |


## Codex 실행

원천 조직·역할 ID는 보존한다. 호출 대상에 따라 Claude → Codex는 샘,
Codex → Claude는 다리오로 부른다. 원천 보관본은 Claude 기준 샘 표기를 유지한다. 상세 조직·역할표는
`.codex/ju-source/docs/ORG.md`, 실제 대응은 `.codex/organization.json`을 읽는다.
