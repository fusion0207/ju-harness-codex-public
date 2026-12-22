---
name: ops-team
description: "운영 지원 오케스트레이터(활성) — ① 고객대응(문의·오류 → 바로 실행할 안내문, 오류코드→조치 사전) ② FAQ 분석(문의 로그 패턴·근본 원인·개선 티켓) ③ 문서 점검(도움말·사용자 매뉴얼·서비스 가이드·README를 실제 동작과 대조해 갱신 초안) → support-kb.md. '고객 문의 답변', '이 오류 어떻게 안내', 'FAQ 만들어/분석', '문의 많은 거', '매뉴얼·가이드·도움말 검토·최신화', '온보딩 문서', 'README 맞는지'와 후속('FAQ만 다시', 'KB 갱신')에 사용. 릴리스 노트·공지는 research-team(techwriter), 결함 수정은 webdev-pipeline. 직접 호출이 아니면 chief 경유. 호칭: 토니(Tony)."
---

# ops-team — 원천 전체 절차의 Codex 실행 진입점

원천 스킬: `.codex/ju-source/skills/ops-team/SKILL.md`. 그 본문·Phase·역할표·산출물·참조·재호출 절차를 **전부 읽어 그대로 수행한다**. 이 진입점은 요약본이나 역할 병합이 아니다.

1. 먼저 `.agents/skills/chief/references/codex-core.md`를 읽는다. 전체 호환 계약은 필요할 때 `.agents/skills/chief/references/codex-runtime.md`에서 확인한다.
2. `.codex/ju-source/skills/ops-team/SKILL.md`의 전체 본문을 읽고 필요한 참조는 `.codex/ju-source/skills/ops-team/` 아래에서 찾는다. 원문 상대경로는 그 원문 파일 기준으로 해석한다.
3. 원천의 역할 이름을 보존한다. Codex 네이티브 역할 ID는 하이픈을 밑줄로 바꾼 이름이다. 전체 대응은 `.codex/organization.json`에 있다. 팀장은 해당 팀 스킬을 운영하며 크루를 공용 역할로 합치지 않는다.
4. Codex 메인의 외주실장은 다리오(Claude), Claude 메인의 Codex 외주는 샘이다. 원천의 외주 호출은 `ju-cross-review`를 따른다. Claude 전용 도구·모델·개인 경로·훅 호출만 Codex 런타임 계약으로 치환한다. 원천 shell hook과 설치·배포·workflow 코드를 검토 없이 실행하지 않는다. 단계·검사·자문을 생략할 수 없으면 UNVERIFIED로 기록하고 독립 작업을 계속한다.
5. 보고는 실장/팀장 호칭과 시스템 역할을 병기하고 실제 편성·검사·자문·게이트·미실행을 구분한다.
6. 지식 문서·공통 규칙은 `ju-orchestrator/scripts/kb_search.py`로 먼저 검색하고 상위 3건의 경로:줄만 브리프에 전달한다. 코드 검증은 최신 `verification-tiers.md`를 우선하며 `ju-loop`로 회차·H/M·Low 백로그를 분리한다.
7. 대상 프로젝트의 AGENTS.md·CLAUDE.md와 .harness/team-refs/ops-team.md가 있으면 먼저 읽는다. 프로젝트 고유 설정·이력은 해당 저장소에만 두고 기존 이관 내용을 중복 작성하지 않는다.
