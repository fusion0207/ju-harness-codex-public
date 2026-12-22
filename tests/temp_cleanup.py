"""검사 전용 임시 폴더 정리. 재생성 경합만 제한적으로 재시도한다."""
import errno
from pathlib import Path
import tempfile
import time


class RetryingTemporaryDirectory(tempfile.TemporaryDirectory):
    def cleanup(self):
        for attempt in range(4):
            try:
                super().cleanup()
                return
            except OSError as exc:
                if exc.errno != errno.ENOTEMPTY:
                    raise
                if attempt == 3:
                    try:
                        remaining = ', '.join(sorted(p.name for p in Path(self.name).iterdir()))
                    except OSError:
                        remaining = '(목록 조회 실패)'
                    exc.add_note(f'임시 폴더 정리 4회 실패. 남은 항목: {remaining}')
                    raise
                time.sleep(0.05 * (attempt + 1))
