#!/usr/bin/env python3
"""Generate complete Codex entrypoints from the immutable Claude organization."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE_COMMIT = "445db74ac47d38a2ff102d32d8ef0bfc2e6805da"
TEAMS = {"research-team": "가트너", "webdev-pipeline": "에반", "audit-team": "밥",
         "datapipe-team": "랄프", "campaign-team": "데이비드", "strategy-team": "마이클",
         "design-team": "조니", "youtube-team": "지미", "cost-team": "월튼",
         "ops-team": "토니", "lib-team": "듀이"}
NAMES = {"chief": "실장", "chief-strategist": "찰리", "chief-external": "다리오",
         "chief-squad-leader": "실장 직속 임시 팀장", "chief-verifier-detail": "리처드", "chief-verifier-final": "그레이스", **TEAMS}


def fields(text):
    if not text.startswith("---\n"):
        raise ValueError("Missing source frontmatter.")
    _, header, body = text.split("---", 2)
    result = {}
    for line in header.splitlines():
        m = re.match(r"^(name|description|model|effort):\s*(.+)$", line)
        if m:
            value = m[2]
            if value.startswith('"'):
                try:
                    value = json.loads(value)
                except json.JSONDecodeError:
                    value = value[1:-1]
            result[m[1]] = value
    return result, body.lstrip()


def native_description(text):
    # Runtime wording changes, never removal of a role or its full source duties.
    for old, new in (("Codex 교차검증", "상대 엔진 교차검증"), ("Codex CLI", "상대 엔진 CLI"),
                     ("WebSearch/WebFetch", "검색·원문 조회"), ("Fable 5.1", "원천의 검증 모델 자리"),
                     ("fable", "검증 모델 자리"), ("claude.ai", "일반 채팅")):
        text = text.replace(old, new)
    return text


def role_instructions(name, desc, model, effort, body, readonly):
    title = NAMES.get(name, TEAMS.get(next((t for t in TEAMS if name.startswith(t.split('-')[0]+'-')), ''), '') + " 팀 크루")
    return (f"chief 조직 역할: {name}. 호칭: {title}. {native_description(desc)}\n"
        "이 역할은 원천의 해당 역할과 1:1로 대응한다. 다른 공용 역할로 합치거나 임무를 삭제하지 않는다.\n"
        f"원천 자리의 모델 분류={model or '미지정'}, effort={effort or '기본'}. Claude 모델명은 Codex 모델 ID가 아니다. "
        "실제 모델/effort는 사용자 설정을 상속한다. 자리 난이도·위험에 따른 승격 필요성은 실장에게 보고하고 "
        "지원되는 모델을 명시 승인받았을 때만 바꾼다. 실제 확인할 수 없는 모델 이름은 미확인이라고 보고한다.\n"
        "먼저 .agents/skills/chief/references/codex-core.md를 읽고, 아래 원천의 모든 역할 책임·원칙·"
        "입출력·통신·에러 처리·재호출 절차를 실행한다. 런타임 지시만 위 문서로 치환한다. Codex 메인의 외주실장은 다리오(Claude)이며 원천의 샘(Codex) 호출 지시는 이 방향으로 치환한다. "
        "코드 검증에서 원천의 옛 정밀·최종 검증 문구와 충돌하면 codex-core 및 최신 verification-tiers 계약이 우선한다. "
        "소환·메시지·검사는 실제 노출된 도구로 수행한다. 부모가 최신 패킷·동료 실제 ID·파일 소유권을 제공한다. "
        "검증자는 작업자 대화와 다른 검증자 판정을 받지 않는 새 컨텍스트를 사용한다. "
        "없는 도구·스킬·외부 인증·검사 결과를 만들어내지 않는다. 원천 절대경로는 .codex/ju-source의 대응 자료로 읽는다.\n"
        + ("읽기 전용: 원천에서 결과 파일 쓰기를 요구해도 직접 쓰지 말고 부모에게 내용을 반환하여 기록을 요청한다. "
           "파일 수정과 쓰기 캐시를 만드는 검사는 하지 않는다.\n" if readonly else
           "애플리케이션 수정은 부여된 소유권 안에서만 한다. 감사·QA·리뷰 역할이면 결과 기록과 검사만 허용되고 "
           "제품 소스를 직접 고치지 않는다. 운영 DB·실데이터 변경은 하지 않는다.\n")
        + "\n[원천 역할 책임 전체 — Claude 전용 도구·모델·경로·훅 실행 지시는 Codex 런타임 계약으로 대체]\n" + body)


def generate():
    source = ROOT / ".codex/ju-source"
    files = {}
    skills = []
    roles = []
    for p in sorted((source / "skills").glob("*/SKILL.md")):
        meta, _ = fields(p.read_text())
        name = meta["name"]
        if name != p.parent.name:
            raise ValueError(f"Source skill name mismatch: {p}")
        skills.append(name)
        skill = ROOT / ".agents/skills" / name
        desc = native_description(meta["description"])
        body = (f"# {name} — 원천 전체 절차의 Codex 실행 진입점\n\n"
                f"원천 스킬: `.codex/ju-source/skills/{name}/SKILL.md`. "
                "그 본문·Phase·역할표·산출물·참조·재호출 절차를 **전부 읽어 그대로 수행한다**. "
                "이 진입점은 요약본이나 역할 병합이 아니다.\n\n"
                "1. 먼저 `.agents/skills/chief/references/codex-core.md`를 읽는다. 전체 호환 계약은 필요할 때 `.agents/skills/chief/references/codex-runtime.md`에서 확인한다.\n"
                f"2. `.codex/ju-source/skills/{name}/SKILL.md`의 전체 본문을 읽고 "
                f"필요한 참조는 `.codex/ju-source/skills/{name}/` 아래에서 찾는다. "
                "원문 상대경로는 그 원문 파일 기준으로 해석한다.\n"
                "3. 원천의 역할 이름을 보존한다. Codex 네이티브 역할 ID는 하이픈을 밑줄로 바꾼 이름이다. "
                "전체 대응은 `.codex/organization.json`에 있다. 팀장은 해당 팀 스킬을 운영하며 크루를 공용 역할로 합치지 않는다.\n"
                "4. Codex 메인의 외주실장은 다리오(Claude), Claude 메인의 Codex 외주는 샘이다. 원천의 외주 호출은 `ju-cross-review`를 따른다. Claude 전용 도구·모델·개인 경로·훅 호출만 Codex 런타임 계약으로 치환한다. "
                "원천 shell hook과 설치·배포·workflow 코드를 검토 없이 실행하지 않는다. "
                "단계·검사·자문을 생략할 수 없으면 UNVERIFIED로 기록하고 독립 작업을 계속한다.\n"
                "5. 보고는 실장/팀장 호칭과 시스템 역할을 병기하고 실제 편성·검사·자문·게이트·미실행을 구분한다.\n"
                "6. 지식 문서·공통 규칙은 `ju-orchestrator/scripts/kb_search.py`로 먼저 검색하고 상위 3건의 경로:줄만 브리프에 전달한다. "
                "코드 검증은 최신 `verification-tiers.md`를 우선하며 `ju-loop`로 회차·H/M·Low 백로그를 분리한다.\n")
        if name in TEAMS:
            body += (f"7. 대상 프로젝트의 AGENTS.md·CLAUDE.md와 .harness/team-refs/{name}.md가 있으면 먼저 읽는다. "
                     "프로젝트 고유 설정·이력은 해당 저장소에만 두고 기존 이관 내용을 중복 작성하지 않는다.\n")
        if name == "chief":
            body += ("\n## 자동 접수\n\n당신(메인 세션)이 **실장(chief)**다. 첫 응답 전 codex-core의 호칭 설정을 확인한다. 사용자가 스킬을 직접 호출하지 않은 "
                     "모든 프로젝트 작업을 먼저 접수한다. `$chief` 명시 호출을 요구하지 않는다. "
                     "찰리(전략실장), 다리오(Claude 외주실장), 리처드(정밀 검증), 그레이스(최종 검증), 팀장 호칭을 그대로 사용한다. "
                     "기본 10개 팀과 추가 서가팀 듀이를 운영한다. 조직표는 .agents/skills/chief/references/organization.md다. "
                     "작은 일을 직접 처리하는 것은 원천 §2의 규칙이며 조직 축소가 아니다. "
                     "기존 체크아웃을 사용하고 사용자 요청 없이 worktree를 만들지 않는다.\n")
        files[skill / "SKILL.md"] = ("---\nname: " + name + "\ndescription: " +
                                      json.dumps(desc, ensure_ascii=False) + "\n---\n\n" + body).encode()
    for p in sorted((source / "agents").glob("*.md")):
        meta, body = fields(p.read_text())
        name = meta["name"]
        readonly = not bool(re.search(r"^  - (Write|Edit)\s*$", p.read_text(), re.M))
        instructions = role_instructions(name, meta["description"], meta.get("model"), meta.get("effort"), body, readonly)
        roles.append({"source_name": name, "native_name": name.replace('-', '_'), "source_model": meta.get("model"),
                      "source_effort": meta.get("effort"), "sandbox": "read-only" if readonly else "workspace-write"})
        files[ROOT / ".codex/agents" / (name + ".toml")] = (
            f'name = "{name.replace("-", "_")}"\n' +
            'description = ' + json.dumps(native_description(meta["description"]), ensure_ascii=False) + '\n' +
            'developer_instructions = ' + json.dumps(instructions, ensure_ascii=False) + '\n' +
            'sandbox_mode = ' + json.dumps(roles[-1]["sandbox"]) + '\n').encode()
    # Preserve orchestration/team-leader seats in addition to all source crew and lead roles.
    for skill, nick in TEAMS.items():
        files[ROOT / ".codex/agents" / (skill + ".toml")] = (
            f'name = "{skill.replace("-", "_")}"\n' +
            'description = ' + json.dumps(f"chief 조직 {nick} 팀장. {skill}의 전체 원천 팀 절차·크루·도메인 검증을 운영한다.", ensure_ascii=False) + '\n' +
            'developer_instructions = ' + json.dumps(
                f"너는 {nick}({skill}) 팀장이다. .agents/skills/{skill}/SKILL.md 및 지정된 원천 전체 절차를 읽는다. "
                "실장의 브리프·파일 소유권·완료 기준을 따른다. 해당 팀의 모든 크루 역할·단계를 보존한다. "
                "M 이상은 해당 원천 <팀>-lead 역할을 우선 사용한다. 이 팀 스킬 진입 역할은 기존 호출 호환용이다. "
                "실장이 명시 위임하고 런타임이 지원하는 경우에만 크루 소환을 수행하며 "
                "그 외에는 실장에게 역할별 실제 소환을 요청한다. 재귀 소환을 임의로 확대하지 않는다. "
                "전략 자문·외주 자문·정밀·최종 검증의 호출 판단은 실장에게 보고한다. "
                "독립 검증 미실행은 APPROVE가 아니다. 최신 패킷·동료 ID·전체 원천 역할 정의를 크루에게 전달한다.", ensure_ascii=False) + '\n' +
            'sandbox_mode = "workspace-write"\n').encode()
    manifest = {"source_repository": "fusion0207/ju-harness-public", "source_commit": SOURCE_COMMIT,
        "main": {"name": "chief", "nickname": "실장"}, "names": NAMES, "teams": TEAMS,
        "source_skills": skills, "source_roles": roles,
        "external_review": {"claude_to_codex": {"nickname": "샘", "provider": "Codex", "entrypoint": "cross_codex.py"},
                            "codex_to_claude": {"nickname": NAMES["chief-external"], "provider": "Claude", "entrypoint": "cross_claude.py"}},
        "source_path_aliases": {".gitignore": "GITIGNORE.source.txt"},
        "source_files": {(".gitignore" if p.name == "GITIGNORE.source.txt" else str(p.relative_to(source))): hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in sorted(source.rglob('*')) if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'}}
    files[ROOT / ".codex/organization.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
    return files


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    files = generate()
    changed = [str(p.relative_to(ROOT)) for p, data in files.items() if not p.exists() or p.read_bytes() != data]
    if args.check:
        print("PASS: complete organization synchronized" if not changed else "FAIL: " + ', '.join(changed))
        return 1 if changed else 0
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    print(f"Generated {len(files)} files; all source skills and roles preserved.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
