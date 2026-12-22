#!/usr/bin/env python3
"""Bounded repair loop ledger. Recorded claims do not execute or prove review."""
import argparse
import json
from pathlib import Path
import sys

TIERS = ('T0', 'T1', 'T2', 'T2c')

VERDICTS = ("APPROVE", "REQUEST_CHANGES", "UNVERIFIED")


def judge(rounds, revision, limit=3):
    if not rounds or rounds[-1]["revision"] != revision:
        return "UNVERIFIED"
    last = rounds[-1]
    if last["verdict"] == "UNVERIFIED":
        return "UNVERIFIED"
    if last["verdict"] == "APPROVE":
        return "DONE" if last["checks_passed"] and not last["findings"] else "UNVERIFIED"
    if len(rounds) >= 2:
        prev = rounds[-2]
        if set(prev["findings"]) & set(last["findings"]):
            return "OSCILLATION"
        if prev["verdict"] == "REQUEST_CHANGES" and len(last["findings"]) >= len(prev["findings"]):
            return "STALL"
    if len(rounds) >= limit:
        return "EXHAUSTED"
    return "CONVERGING"


def judge_code(rounds, revision, tier, limit=2):
    """코드 레인은 최대 2회, Low는 차단하지 않는다. 기존 장부 판정은 유지한다."""
    cap = min(limit, 1 if tier == 'T0' else 2)
    if len(rounds) > cap:
        return 'EXHAUSTED'
    return judge(rounds, revision, cap)


def load(path):
    if not path.exists():
        return {"schema": 1, "rounds": []}
    state = json.loads(path.read_text())
    if not isinstance(state, dict) or state.get("schema") not in (1, 2) or not isinstance(state.get("rounds"), list):
        raise ValueError("Invalid loop ledger; preserve and diagnose it.")
    if state['schema'] == 2 and (state.get('tier') not in TIERS or state.get('lane') not in ('cross', 'v1')
            or state.get('blocking_policy', 'high_medium') not in ('high_only', 'high_medium')
            or (state.get('blocking_policy') == 'high_only' and state.get('lane') != 'v1')):
        raise ValueError('Invalid code lane; preserved.')
    for row in state["rounds"]:
        if (not isinstance(row, dict) or row.get("verdict") not in VERDICTS
                or not isinstance(row.get("revision"), str)
                or not isinstance(row.get("findings"), list)
                or any(not isinstance(f, str) for f in row["findings"])
                or not isinstance(row.get("checks_passed"), bool)):
            raise ValueError("Malformed round; preserve and diagnose it.")
        if state['schema'] == 2:
            severity = row.get('severity')
            if (not isinstance(severity, dict) or set(severity) != {'high', 'medium', 'low'}
                    or any(not isinstance(v, list) or any(not isinstance(i, str) or not i for i in v)
                           for v in severity.values())
                    or set(row['findings']) != set(severity['high'] +
                          ([] if state.get('blocking_policy') == 'high_only' else severity['medium']))):
                raise ValueError('Invalid severity findings; preserved.')
    return state


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--file", type=Path, required=True)
    p.add_argument("--revision", required=True, help="Exact source/diff fingerprint, not just dirty HEAD.")
    p.add_argument("--limit", type=int, help='기존 장부 기본 3회, 코드 장부는 최대 2회(T0 1회).')
    p.add_argument('--tier', choices=TIERS)
    p.add_argument('--lane', choices=['cross', 'v1'], default='cross')
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("add")
    a.add_argument("--verdict", choices=VERDICTS, required=True)
    a.add_argument("--reviewer", required=True)
    a.add_argument("--finding", action="append", default=[])
    a.add_argument("--checks-passed", action="store_true")
    a.add_argument('--high', action='append', default=[])
    a.add_argument('--medium', action='append', default=[])
    a.add_argument('--low', action='append', default=[], help='비차단 백로그 ID. 상한·정체 계산에서 제외.')
    sub.add_parser("check")
    args = p.parse_args()
    try:
        if args.limit is not None and args.limit < 1:
            raise ValueError("limit must be positive.")
        if any(p.is_symlink() for p in (args.file.absolute(), *args.file.absolute().parents)):
            raise ValueError('Ledger symlink preserved.')
        state = load(args.file)
        if args.tier:
            if state['schema'] == 1:
                if state['rounds']:
                    raise ValueError('기존 장부에 위험도를 덧씌울 수 없습니다. 별도 코드 장부를 사용하세요.')
                state = {'schema': 2, 'tier': args.tier, 'lane': args.lane, 'rounds': [],
                         'blocking_policy': 'high_only' if args.lane == 'v1' else 'high_medium'}
            elif state['tier'] != args.tier or state['lane'] != args.lane:
                raise ValueError('장부의 위험도·레인을 바꿀 수 없습니다.')
        elif state['schema'] == 2:
            raise ValueError('코드 장부의 --tier와 --lane을 명시하세요.')
        limit = args.limit or (2 if args.tier else 3)
        if args.tier:
            limit = min(limit, 1 if args.tier == 'T0' or args.lane == 'v1' else 2)
        if args.command == "add":
            if not args.tier and (args.high or args.medium or args.low):
                raise ValueError('심각도 구분에는 --tier가 필요합니다.')
            severity = {'high': sorted(set(args.high + args.finding)),
                        'medium': sorted(set(args.medium)), 'low': sorted(set(args.low))}
            if any(not f.strip() for fs in severity.values() for f in fs):
                raise ValueError('발견 ID는 비어 있을 수 없습니다.')
            if any(set(severity[a]) & set(severity[b]) for a, b in [('high', 'medium'), ('high', 'low'), ('medium', 'low')]):
                raise ValueError('같은 발견을 여러 심각도로 기록할 수 없습니다.')
            findings = sorted(set(args.finding + args.high +
                              ([] if state.get('blocking_policy') == 'high_only' else args.medium)))
            if args.verdict == "REQUEST_CHANGES" and not findings:
                raise ValueError("REQUEST_CHANGES needs stable finding IDs.")
            if args.verdict == "APPROVE" and findings:
                raise ValueError("APPROVE cannot retain blocking findings.")
            if args.tier and len(state['rounds']) >= limit:
                raise ValueError('회차 상한 도달. 남은 H/M과 수정 이력을 보고하세요.')
            if args.tier and state['rounds']:
                previous = judge_code(state['rounds'], state['rounds'][-1]['revision'], args.tier, limit)
                if previous in ('OSCILLATION', 'STALL', 'EXHAUSTED'):
                    raise ValueError('중단 판정 장부를 더 돌릴 수 없습니다. 원인 진단과 사용자 결정이 필요합니다.')
            row = {"revision": args.revision, "verdict": args.verdict,
                "reviewer": args.reviewer, "findings": findings, "checks_passed": args.checks_passed}
            if args.tier:
                row['severity'] = severity
            state["rounds"].append(row)
            args.file.parent.mkdir(parents=True, exist_ok=True)
            tmp = args.file.with_suffix(".tmp")
            with tmp.open("x") as f:
                json.dump(state, f, ensure_ascii=False, indent=2)
            tmp.replace(args.file)
        result = (judge_code(state['rounds'], args.revision, args.tier, limit) if args.tier
                  else judge(state['rounds'], args.revision, limit))
        print(result)
        return {"DONE": 0, "CONVERGING": 0, "UNVERIFIED": 2,
                "STALL": 3, "OSCILLATION": 4, "EXHAUSTED": 5}[result]
    except (ValueError, OSError) as exc:
        print(f"UNVERIFIED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
