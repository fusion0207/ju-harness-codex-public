import errno
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from temp_cleanup import RetryingTemporaryDirectory


class CleanupTests(unittest.TestCase):
    def test_file_created_at_final_rmdir_is_removed_on_retry(self):
        directory = RetryingTemporaryDirectory()
        root = Path(directory.name)
        (root / 'fixture').write_text('fixture')
        original = os.rmdir
        raced = False

        def rmdir(path, *, dir_fd=None):
            nonlocal raced
            if os.fspath(path) == directory.name and not raced:
                raced = True
                (root / 'late-file').write_text('created after directory scan')
            return original(path, dir_fd=dir_fd)

        try:
            with patch('os.rmdir', side_effect=rmdir), patch('temp_cleanup.time.sleep') as wait:
                directory.cleanup()
                self.assertTrue(raced)
                wait.assert_called_once()
            self.assertFalse(root.exists())
        finally:
            directory.cleanup()

    def test_persistent_nonempty_error_still_fails(self):
        directory = RetryingTemporaryDirectory()
        try:
            error = OSError(errno.ENOTEMPTY, 'fixture remains nonempty')
            with patch.object(tempfile.TemporaryDirectory, 'cleanup', side_effect=error) as cleanup, \
                    patch('temp_cleanup.time.sleep') as wait:
                with self.assertRaises(OSError) as caught:
                    directory.cleanup()
                self.assertEqual(caught.exception.errno, errno.ENOTEMPTY)
                self.assertEqual(cleanup.call_count, 4)
                self.assertEqual(wait.call_count, 3)
        finally:
            directory.cleanup()

    def test_other_errors_fail_immediately(self):
        directory = RetryingTemporaryDirectory()
        try:
            with patch.object(tempfile.TemporaryDirectory, 'cleanup', side_effect=PermissionError(errno.EACCES, 'fixture denied')) as cleanup, \
                    patch('temp_cleanup.time.sleep') as wait:
                with self.assertRaises(PermissionError):
                    directory.cleanup()
                self.assertEqual(cleanup.call_count, 1)
                wait.assert_not_called()
        finally:
            directory.cleanup()


if __name__ == '__main__':
    unittest.main()
