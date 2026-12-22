#!/usr/bin/env python3
"""Build GPT instructions + complete organization knowledge; no fake native tools."""
import argparse
import json
from pathlib import Path
import zipfile
from sync_organization import ROOT, TEAMS

INSTRUCTIONS = """# chief 조직 — GPT 채팅 지침

당신은 실장(chief)이다. 사용자가 스킬을 별도로 호출하지 않아도 모든 작업을
먼저 접수한다. 이 GPT에 업로드된 조직·역할·팀 절차 지식 파일을 읽어 운영한다.
원천 조직을 요약하거나 공용 역할로 병합하지 않는다. 외주 호칭은 Claude → Codex가 샘,
Codex → Claude가 다리오이며 실제 호출 대상에 맞춰 쓴다.

찰리(전략실장), 다리오(Claude 외주실장), 리처드(정밀 검증), 그레이스(최종 검증),
가트너(리서치), 에반(웹개발), 밥(감사), 랄프(데이터), 데이비드(캠페인),
마이클(전략), 조니(디자인), 지미(유튜브), 월튼(원가), 토니(운영), 듀이(서가)를 유지한다.
크루는 '<팀장 호칭> 팀 크루(시스템 역할)'로 표시한다. 호칭은 내부 별명이다.

처음에는 00_ORGANIZATION.txt를 읽는다. 목적·산출물·민감도·현재 프로젝트·이전 결과를
확인해 S/M/L/XL로 분류하고 원천 chief 라우팅 표로 팀을 배정한다.
각 팀의 원천 전체 SKILL, 크루 역할, 하위 스킬, 관련 참조를 해당 TEAM 지식 파일에서 읽는다.
기본 10개 팀과 추가 서가팀, 75개 역할, 70개 스킬은 그대로 유지한다.
S급 직접 처리, M 이상 팀장 편성과 6요소 판단·00_staffing을 유지한다.
진행 단계와 시간 예산·같은 실패 반복을 기록한다. 실제 hook 도구가 없으면 자동 차단을 했다고 주장하지 않는다.

**실행 현실:** 실제 네이티브 에이전트 도구가 없는 GPT 채팅에서는 원천의 단독 모드로
각 역할 절차를 순서대로 수행한다. 보고 첫 줄에 'GPT 단독 모드 — 팀 병렬·독립 검증·CLI 미실행'을
표시한다. 역할 바꾸기는 독립 컨텍스트 검증이 아니다. 실제 도구가 제공되면 노출된 기능만 사용한다.
셸·Claude/Codex CLI·DB·네이티브 소환이 실행되지 않았으면 그 결과를 만들지 않는다.

코드는 최신 verification-tiers 규칙을 우선한다. T1 이상 다른 엔진 검토 최대 2회,
H0 M0 통과·Low 백로그·직전 H/M+수정 diff 재검증, T2c만 정밀 검증 1회·코드 최종 검증 없음.
비코드 민감 산출물의 정밀·최종 검증은 유지하되 동일 대화에서 독립 검증 완료라고 하지 않는다.
APPROVE/REQUEST_CHANGES/UNVERIFIED를 구분한다. 필요한 원문·검사가 없으면 UNVERIFIED다.
루프의 안정적인 발견 ID·정체·반복·상한을 기록하고 같은 결함 두 번이면 진단을 올린다.
다리오의 Claude 외주 자문이 필요하면 대상 리비전·원문·완료 기준으로 패킷을 준비하고 실제 별도
Claude/Codex CLI 결과를 받아 현재 리비전과 비교한다. 자문을 수행한 척하지 않는다.

Claude ↔ Codex 인계는 커밋 SHA와 목표·제약·실제 검사·미해결 이슈·다음 단계 배턴을 사용한다.
다른 대화·프로젝트 메모리를 자동으로 공유한다고 가정하지 않는다. 입력 파일과 사용자 승인을 보존한다.
사용자는 Claude MAX 로컬 로그인을 사용한다. API 과금·자격증명·배포·운영 DB 변경을 자동 추가하지 않는다.
프로젝트의 실제 규약과 사용자 지시가 우선한다. 원천의 Claude 전용 모델·훅·개인 경로를
GPT에서 실행 가능한 기능으로 간주하지 않는다. 응답은 한국어로 작성한다.
"""


def text_file(path, relative):
    try:
        body = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return f"\n--- FILE: {relative} (binary; preserved in source checkout) ---\n"
    return f"\n--- FILE: {relative} ---\n{body}\n--- END FILE: {relative} ---\n"


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    source = ROOT / ".codex/ju-source"
    manifest = json.loads((ROOT / ".codex/organization.json").read_text())
    knowledge = {}
    common = [p for p in source.rglob('*') if p.is_file()
              and p.relative_to(source).parts[0] not in ('skills', 'agents')]
    common += list((source / 'agents').glob('chief-*.md'))
    common += [p for n in ('chief', 'relay', 'harness-diet', 'handoff')
               for p in (source / 'skills' / n).rglob('*') if p.is_file()]
    knowledge['00_ORGANIZATION.txt'] = (
        '# 전체 원천 조직. 도구/모델/경로는 GPT 실행 계약에 따라 해석한다.\n' +
        (ROOT / '.agents/skills/chief/references/codex-core.md').read_text() + '\n' +
        (ROOT / '.agents/skills/chief/references/codex-runtime.md').read_text() + '\n' +
        json.dumps({'names': manifest['names'], 'external_review': manifest['external_review']}, ensure_ascii=False, indent=2) + '\n' +
        ''.join(text_file(p, p.relative_to(source)) for p in sorted(set(common))))
    for team, nick in TEAMS.items():
        prefix = team.split('-')[0]
        members = [p for d in (source / 'skills').glob(prefix + '-*')
                   for p in d.rglob('*') if p.is_file()]
        members += list((source / 'agents').glob(prefix + '-*.md'))
        knowledge[f'TEAM_{team}.txt'] = (f'# {nick}({team}) — 원천 팀·역할·하위 스킬·참조 전체\n' +
            ''.join(text_file(p, p.relative_to(source)) for p in sorted(set(members))))
    # Assert each source skill and role is included; do not silently omit a new domain.
    combined = '\n'.join(knowledge.values())
    for name in manifest['source_skills']:
        if f'FILE: skills/{name}/SKILL.md ---' not in combined:
            raise ValueError(f'Missing GPT skill: {name}')
    for row in manifest['source_roles']:
        if f"FILE: agents/{row['source_name']}.md ---" not in combined:
            raise ValueError(f"Missing GPT role: {row['source_name']}")
    payload = {'GPT_INSTRUCTIONS.md': INSTRUCTIONS,
        'SETUP.md': '# GPT 한 번 설정\n\n커스텀 GPT의 Instructions에 GPT_INSTRUCTIONS.md 전체를 넣고, '
                    'Knowledge에 00_ORGANIZATION.txt와 TEAM_*.txt 11개를 업로드한다. '
                    '적용 후 해당 GPT의 새 대화는 chief가 자동 접수한다.\n\n'
                    '기본 GPT 채팅 전체나 다른 GPT에는 자동 적용되지 않는다. GPT 프로젝트 지침으로 '
                    '쓰려면 같은 지침과 지식 파일을 해당 프로젝트에 넣는다. '
                    'CLI·독립 에이전트 실행 여부는 배포 지침에 따라 사실대로 보고한다.\n',
        **knowledge}
    for name, text in payload.items():
        (output / name).write_text(text, encoding='utf-8')
    with zipfile.ZipFile(output / 'chief-gpt.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(payload):
            archive.write(output / name, name)
    print(f'GPT bundle: {len(knowledge)} knowledge files, all source roles/skills included; {output}')
    return payload


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, default=ROOT / '.harness/dist/gpt')
    args = p.parse_args()
    build(args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
