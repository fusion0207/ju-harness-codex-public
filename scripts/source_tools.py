"""Codex 경로에서 보존된 원천 도구를 불러온다. 원천 파일은 수정하지 않는다."""
import importlib.util
from pathlib import Path
import sys


def source_root():
    for parent in Path(__file__).resolve().parents:
        candidate = parent / '.codex/ju-source'
        if (candidate / 'scripts/kb-search.py').is_file():
            return candidate
    raise ValueError('원천 도구 없음: 전체 조직을 먼저 설치하세요.')


def load_source(name):
    path = source_root() / 'scripts' / name
    spec = importlib.util.spec_from_file_location('ju_' + path.stem.replace('-', '_'), path)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module
