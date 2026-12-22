#!/usr/bin/env python3
"""보존된 단계별 소요 기록 도구의 Codex 진입점. 기록은 실행 증명이 아니다."""
import sys
from source_tools import load_source


if __name__ == '__main__':
    args = sys.argv[1:]
    if args[:1] == ['--sum']:
        args = ['sum', *args[1:]]
    sys.exit(load_source('stage-time.py').main(args))
