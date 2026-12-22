#!/usr/bin/env python3
"""Codex 지식 검색. Claude 설정을 쓰지 않고 프로젝트의 무시된 캐시를 사용한다."""
import os
from pathlib import Path
import sys
from source_tools import load_source, source_root


def main(argv=None):
    module = load_source('kb-search.py')
    module.JU = str(source_root())
    # 호출자가 지정한 검색 범위와 무관하게 캐시는 실제 작업 프로젝트에 둔다.
    cache = Path(os.environ.get('JU_KB_CACHE') or Path(module.repo_root()) / '.harness/cache/kb')
    if any(p.is_symlink() for p in (cache, *cache.parents)):
        raise ValueError('검색 캐시의 심볼릭 링크를 보존했습니다. 안전한 JU_KB_CACHE를 지정하세요.')
    module.CACHE = str(cache)
    return module.main(sys.argv[1:] if argv is None else argv)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(f'검색 실패: {exc}', file=sys.stderr)
        sys.exit(2)
