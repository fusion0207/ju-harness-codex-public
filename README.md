# Codex 공통 하네스

Claude 공개 원천 [ju-harness-public](https://github.com/fusion0207/ju-harness-public/tree/445db74ac47d38a2ff102d32d8ef0bfc2e6805da)의 486개 파일, 75개 역할과 70개 스킬을 보존한다. Codex에서 11개 팀을 운영하며 원천 전용 도구와 모델 지시는 실행 계약으로 변환한다.

## 프로젝트에 적용

Python 3.11 이상에서 저장소 루트에서 실행한다. 대상은 기존 프로젝트 디렉터리다.

```sh
python3 scripts/install.py --target /path/to/project --dry-run
python3 scripts/install.py --target /path/to/project
```

새 Codex 세션에서 AGENTS.md와 .agents/skills/chief/SKILL.md를 읽는다.
실장 호칭과 사용자 호칭은 프로젝트의 설정을 우선한다. 프로젝트 규칙·검증 명령·업무 자료는 대상 AGENTS.md, CLAUDE.md, .harness/team-refs/<팀>.md에서 관리한다. 이관 전에는 Git 이력과 현재 파일을 대조해 빠진 내용만 프로젝트에 추가한다. 공통 설치기는 프로젝트의 리뷰 스크립트를 교체하지 않는다.
기존 설치의 사용자 수정 충돌은 적용 전 확인한다. 전역 설정은 [Mac 안내](docs/MAC_UPDATE.md)를 참고한다.

## 검증과 배포

Claude → Codex는 샘(cross_codex.py), Codex → Claude는 다리오(cross_claude.py)다. 실제 호출의 패킷과 판정을 확인하며 인증 실패는 UNVERIFIED로 남긴다. 리처드는 정밀 검증, 그레이스는 최종 검증을 담당한다. 코드 검증은 원천 rules/verification-tiers.md와 Codex 실행 계약을 따른다.

```sh
python3 scripts/sync_organization.py --check
python3 .agents/skills/harness/scripts/validate.py --project .
python3 -m unittest discover -s tests
python3 scripts/dist_gpt.py --output .harness/dist/gpt
```

GPT 지식 파일은 [설정 안내](docs/GPT_SETUP.md)에 따라 사용한다. GPT 단독 실행과 외부 모델 검증을 구분한다.

## 라이선스

이 프로젝트에서 새로 작성한 코드는 [MIT 라이선스](LICENSE)를 따른다. 외부에서 가져온 파일과 그 수정본에는 해당 원본의 라이선스 조건이 계속 적용된다.

- Claude 하네스의 [MIT 라이선스](.codex/ju-source/LICENSE)와 [외부 자료별 고지](.codex/ju-source/THIRD_PARTY_NOTICES.md)를 함께 제공한다.
- revfactory 기반 Codex 도구의 [Apache License 2.0](licenses/codex-harness-LICENSE)과 [NOTICE](licenses/codex-harness-NOTICE)를 보존한다. 적용 범위는 [설계 문서](docs/DESIGN.md#외부-코드-고지)에서 확인할 수 있다.
