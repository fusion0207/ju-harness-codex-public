---
name: audit-security-review
description: "대상 프로젝트 코드의 보안 감사 절차. 프로젝트의 인증 게이트 구조(미들웨어/proxy·레이아웃 게이트·세션 헬퍼)를 먼저 파악해 진입점 게이트 표를 만들고, 게이트를 거치지 않는 진입점, 소유권(IDOR), 입력 검증, 비밀값·개인정보 노출, raw 쿼리 결합, SSRF/XSS, 감사로그 누락을 점검해 발견 파일을 만든다. audit-security 에이전트가 사용. '보안 취약점 점검', '권한 게이트 확인', '이 액션을 다른 사용자가 호출 가능한지' 요청 시에도 사용. 범용 취약점 스캔은 security-review 스킬(있을 때)."
---

# audit-security-review — 원천 전체 절차의 Codex 실행 진입점

원천 스킬: `.codex/ju-source/skills/audit-security-review/SKILL.md`. 그 본문·Phase·역할표·산출물·참조·재호출 절차를 **전부 읽어 그대로 수행한다**. 이 진입점은 요약본이나 역할 병합이 아니다.

1. 먼저 `.agents/skills/chief/references/codex-core.md`를 읽는다. 전체 호환 계약은 필요할 때 `.agents/skills/chief/references/codex-runtime.md`에서 확인한다.
2. `.codex/ju-source/skills/audit-security-review/SKILL.md`의 전체 본문을 읽고 필요한 참조는 `.codex/ju-source/skills/audit-security-review/` 아래에서 찾는다. 원문 상대경로는 그 원문 파일 기준으로 해석한다.
3. 원천의 역할 이름을 보존한다. Codex 네이티브 역할 ID는 하이픈을 밑줄로 바꾼 이름이다. 전체 대응은 `.codex/organization.json`에 있다. 팀장은 해당 팀 스킬을 운영하며 크루를 공용 역할로 합치지 않는다.
4. Codex 메인의 외주실장은 다리오(Claude), Claude 메인의 Codex 외주는 샘이다. 원천의 외주 호출은 `ju-cross-review`를 따른다. Claude 전용 도구·모델·개인 경로·훅 호출만 Codex 런타임 계약으로 치환한다. 원천 shell hook과 설치·배포·workflow 코드를 검토 없이 실행하지 않는다. 단계·검사·자문을 생략할 수 없으면 UNVERIFIED로 기록하고 독립 작업을 계속한다.
5. 보고는 실장/팀장 호칭과 시스템 역할을 병기하고 실제 편성·검사·자문·게이트·미실행을 구분한다.
6. 지식 문서·공통 규칙은 `ju-orchestrator/scripts/kb_search.py`로 먼저 검색하고 상위 3건의 경로:줄만 브리프에 전달한다. 코드 검증은 최신 `verification-tiers.md`를 우선하며 `ju-loop`로 회차·H/M·Low 백로그를 분리한다.
