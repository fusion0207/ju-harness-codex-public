---
name: ju-loop
description: "위험도별 검증 루프. 최대 회차·H/M 차단·Low 백로그·수정 diff 재검증·실제 검사와 독립 레인의 미완료를 보존한다."
---

# 위험도별 검증 루프

원천 체크아웃 도구는 `scripts/`, 설치본은 `.agents/skills/ju-orchestrator/scripts/` 아래다.
실습과 경로별 설정은 하네스의 `docs/LOOP.md`, 설치본의 `.agents/skills/ju-orchestrator/references/docs/LOOP.md`를 읽는다.
코드 작업은 최신 `.codex/ju-source/rules/verification-tiers.md`를 기준으로 한다.

1. 수용 기준·필수 검사·변경 범위·레인을 먼저 고정한다. `risk_tier.py --repo <루트>
   --range <검증 기준>..HEAD`로 위험도를 낸다. 미커밋 변경은 `--range` 없이 검사한다.
   코드 T0는 배포 묶음 1회, T1/T2/T2c의 다른 엔진 레인은 최대 2회다.
   Codex 메인에서는 다리오의 실제 Claude MAX가 다른 엔진이다. T2c는 별도 리처드(정밀 검증) 1회도
   필요하다. 코드 최종 검증은 사용하지 않는다. 민감한 비코드 산출물은 정밀 검증 후 최종 검증을 거친다.
2. 구현 → 실제 영향 범위 검사 → 새 컨텍스트 리뷰 → 발견 근거로 수정한다.
   재검증 패킷은 직전 H/M 목록과 **그 수정 diff**다. 회귀는 실제 검사로 확인한다.
   이미 통과한 전체 변경을 매번 리뷰시키지 않는다. 기준·assertion을 낮추지 않는다.
3. 레인마다 별도 `.harness/loops/<묶음>-<레인>.json`을 사용한다. 예:

   ```bash
   python3 scripts/loop.py --file .harness/loops/update-cross.json --revision <원문-diff-해시> --tier T2 --lane cross add --reviewer <실제-ID> --verdict REQUEST_CHANGES --high AUTH-001 --medium API-002 --low STYLE-003
   python3 scripts/loop.py --file .harness/loops/update-cross.json --revision <수정후-해시> --tier T2 --lane cross add --reviewer <실제-ID> --verdict APPROVE --checks-passed --low STYLE-003
   ```

4. 다른 엔진 레인은 **H0 M0 + 필수 검사 실제 통과**가 완료 조건이다. 정밀 검증은 High 이상만
   차단하고 일반 Medium·Low는 참고 사항이다. 돈·권한·데이터 손실에 닿는 Medium은 High로
   올려 기록한다. 새 정밀 검증 장부는 `blocking_policy: high_only`를 저장한다. 기존 장부의
   엄격한 판정은 조용히 낮추지 않고 유지한다. Low는 차단하지 않으며 장부의
   `severity.low`에 보존한다. `docs/knowledge/low-backlog.md` 또는 `_workspace/low_backlog.md`에
   날짜·파일:줄·내용·출처 회차를 남겨 주 1회 묶음으로 처리한다. Low 0을 위해 반복하지 않는다.
   안정적인 발견 ID를 바꾸어 반복 감지를 회피하지 않는다.
5. `check`는 DONE/CONVERGING(0), UNVERIFIED(2), STALL(3), OSCILLATION(4), EXHAUSTED(5).
   CONVERGING은 완료가 아니다. 같은 발견 2회·발견 수 정체·상한에서 멈추고 사용자님께
   남은 H/M·시도·재현 근거와 다음 진단을 보고한다. `--limit`으로 코드 상한을 늘릴 수 없다.
6. revision은 관련 원문·미추적 파일·diff를 포함한 해시다. dirty HEAD만 쓰지 않는다.
   모든 필수 레인이 **현재 revision**에서 DONE이어야 한다. T2c의 정밀 검증은 별도 파일에
   `--tier T2c --lane v1`로 기록한다. 상태 파일은 실제 실행·검증 독립성의 증명이 아니다.
7. `stage_time.py --dir <실행 폴더> start|end <단계> [결과]`, `show`로 소요를 남긴다.
   패킷·리포트·캡처·장부는 무시된 `.harness/`·`_workspace/`에 둔다. 기록만을 위한
   커밋·CI 반복을 만들지 않는다. 실제 배포 묶음의 검증 요약과 완료 지점만 프로젝트 규약에 맞게 남긴다.
8. 필수 검사 실패·인증 실패·검증자 사망·타임아웃·토큰 부족은 UNVERIFIED다.
   깨진 장부를 지우거나 기존 승인을 새 입력에 재사용하지 않는다. 인계 배턴에는 장부 경로·상태·남은 검사를 넣는다.

기존 비코드 `schema: 1` 장부와 `--finding` 사용은 그대로 지원한다(기본 상한 3회).
코드 장부는 `schema: 2`로 위험도·레인·심각도를 고정한다. 기존 장부를 조용히 변환하지 않는다.
