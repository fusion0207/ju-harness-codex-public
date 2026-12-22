---
name: ju-handoff
description: "Claude ↔ Codex 전환, 토큰 소진, 인수인계, 다음 세션 이어가기 때 커밋 기반 배턴을 생성·검증한다."
---

# 양방향 인수인계

세션의 살아 있는 작업 대장·브랜치 대장과 archive는 원천 `handoff` 스킬을 함께 읽는다.
이 스킬은 엔진 전환의 커밋 기반 배턴을 담당한다. Claude 외주는 다리오, Codex 외주는 샘이다.

- 이전 엔진의 세션·메모리는 공유되지 않는다. Git 커밋과 검토된 배턴이 계약이다.
- 출발: 목표, 다음 작업, 제약, 실제 검사 결과(명령·결과·대상 커밋), 미해결 이슈를 brief JSON에 적는다. 비밀 값·고객 원자료는 넣지 않는다. `docs/handoff-brief.example.json` 형식을 따른다.
- 사용자 요청으로 작업을 커밋한 뒤 깨끗한 체크아웃에서 `handoff.py --project <root> create --brief <file> --target codex|claude --output <root>/.harness/handoffs/<unique>.json`을 실행한다. 자동 커밋/푸시/리셋은 하지 않는다.
- `.harness/`는 Git에 포함되지 않는다. 다른 컴퓨터·클라우드로 이동할 때 배턴을 별도 안전하게 전달한다. 같은 체크아웃이면 경로를 알려준다. Git만 푸시해도 배턴이 전달된다고 가정하지 않는다.
- 도착: `handoff.py --project <root> validate --baton <file>`로 SHA와 애플리케이션 clean 상태를 확인한다. 최초 자동 구성 파일은 설치 영수증의 현재 커밋·파일 해시와 일치할 때만 구분한다. 기존 사용자 수정, 코드 변경, 하네스 재수정 및 다른 staged 내용은 여전히 거부한다. 실패하면 차이를 조사하고 현재 파일을 보존한다. 배턴의 로컬 절대경로를 복원하지 않는다.
- AGENTS.md와 CLAUDE.md 및 실제 소스에서 규약을 다시 읽는다. checks는 이전 엔진이 주장한 결과이며 독립 증명이 아니다. 변경이 있거나 결과가 오래되면 필요한 검사만 재실행한다.
- Claude가 한도에 걸리면 기본 개발·테스트는 Codex에서 이어가고 Claude 교차검증은 UNVERIFIED로 남긴다. 민감 릴리스의 필수 교차검증은 복구 후 수행하며 배포 완료라고 보고하지 않는다.
- 역방향도 같은 배턴을 사용한다. Claude에 첫 프롬프트로 프로젝트 경로, 배턴 경로, 목표와 먼저 수행할 검사를 준다. 상대 엔진 대화를 fork/resume하여 독립 리뷰라고 하지 않는다.
