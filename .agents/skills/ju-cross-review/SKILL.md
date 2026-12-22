---
name: ju-cross-review
description: "Codex 작업에 Claude CLI로 독립 검증 또는 외부 자문을 요청한다. Claude 주도 작업에서 샘(Codex) 역할과 대칭이며 호출 실패는 미검증으로 남긴다."
---

# 다리오(Dario) — Claude 외주 자문·교차검증

Codex → Claude 외주 호칭은 다리오(다리오 아모데이), Claude → Codex는 기존 샘(샘 올트먼)이다. 역할 ID `chief-external`은 보존한다.

1. CLI 버전과 `claude auth status`의 인증 상태, 필요한 변수의 이름·존재만 확인한다. 비밀 값을 출력하거나 채팅에 요청하지 않는다. 로컬은 기존 Claude 로그인 재사용. 클라우드는 환경 설정의 인증·네트워크가 별도 필요하다.
2. 첫 패킷에 목표, base/head SHA, 대상 파일·범위 diff, 원문 계약/호출부, 수용 기준, 실제 테스트 명령·출력, 질문을 담는다. 재검증은 직전 H/M 항목+수정 diff만 보낸다. 작업자 추론·자기 승인·다른 검증자의 판정은 제외한다. 민감 값은 제거하고 운영 원자료를 보내지 않는다.
3. `cross_claude.py --packet <file> --output <unique.json> --mode review|advice` 실행. 모델은 기본 상속, 필요할 때만 지원되는 모델을 명시한다. 100 KB 한도, 기본 300초. 전체 저장소를 무조건 보내지 않는다.
4. 이 호출은 새 임시 작업 디렉터리, 도구 없음, MCP 없음, hooks 없음, 세션 미보존이다. Claude는 전달한 패킷만 검토한다. 소스 전체 탐색·테스트 실행을 했다고 간주하지 않는다.
5. 결과의 packet SHA를 실제 패킷과 비교하고 해당 SHA의 원문·diff가 현재 변경과 같은지 확인한다. 패킷 밖 파일이 바뀌어도 관련 계약이 바뀌었으면 재검증한다. 이 helper는 프로젝트 전체 리비전을 자동 추적하지 않는다.
6. APPROVE(exit 0), REQUEST_CHANGES(exit 1), UNVERIFIED(exit 2). 자문 APPROVE도 테스트 통과나 릴리스 승인으로 쓰지 않는다. 타임아웃, 인증·네트워크·한도 실패, 깨진 출력은 UNVERIFIED.
7. 코드 검증은 최신 verification-tiers.md와 ju-loop를 따른다. T0 배포 묶음 1회, T1 이상 최대 2회. H0 M0이면 Low는 백로그로 분리한다. 필수 교차검증이 불가능하면 개발 가능한 부분은 완료하고 민감 릴리스는 UNVERIFIED로 남긴다.
8. 코드 T2c는 리처드(정밀 검증) 1회 추가, 코드에는 최종 검증이 없다. 비코드 민감 산출물만 기존 정밀 검증→최종 검증을 유지한다. 서로의 판정·작업자 대화를 배제한 새 호출로 수행하며 결과와 실제 검사를 함께 평가한다.

Claude 주도 환경에서는 기존 `skills/chief/scripts/call-codex.py`와 프로젝트 자체 review-packet을 계속 사용한다. 기존 Claude 설정을 이 하네스로 덮어쓰지 않는다.


Claude → Codex 패킷 외주에는 `cross_codex.py --packet <패킷> --output <새 결과.json>`을
사용할 수 있다. 원천 call-codex 및 프로젝트 자체 --cwd 검증 절차는 보존한다.
새 실행기는 15초 진행 표시·시간 제한·프로세스 그룹 종료·엄격 판정·변경 패킷 무효화를
제공한다. 기본 xhigh 유지, --effort high는 범위가 명확한 자문에서 명시 선택한다.
설치만으로 Claude의 기존 호출 경로가 바뀌었다고 주장하지 않는다.


프로젝트 자체 저장소 검증 명령은 그대로 유지한다.
실제 프로세스의 범위·최신 HEAD·패킷SHA·파일 지문·구독 로그인·구조화 판정을 확인한다.
기존 전체 chief 조직과 gate는 유지하고 이 외주 세션의 조직 재편성만 실행하지 않는다.
CLI exit1은 정상 검증의 REQUEST_CHANGES, exit2는 UNVERIFIED이며 같은 호출의 무의미한 반복은 금지한다.
