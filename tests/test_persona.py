import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import install
import persona


class PersonaTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name).resolve() / 'my project'
        self.project.mkdir()
        self.file = self.project / '.harness/persona.json'
        self.helper = self.project / '.agents/skills/ju-orchestrator/scripts/persona.py'
        env = patch.dict(os.environ, {'CODEX_HOME': str(self.project.parent / 'home'),
                                      'JU_USER_TITLE': '', 'JU_LEAD_NAME': ''})
        env.start()
        self.addCleanup(env.stop)

    def call(self, *args):
        result = subprocess.run([sys.executable, str(self.helper), *args], cwd=self.project,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_install_and_reinstall(self):
        config = {'lead_name': '하루', 'user_title': '작가님'}
        self.assertIn(self.file, install.install(self.project, True, **config))
        self.assertEqual(list(self.project.iterdir()), [])
        install.install(self.project, **config)
        self.assertEqual(self.call(), {'lead_name_ko': '하루', 'user_title': '작가님'})
        for rel in ('AGENTS.md', '.harness/install-receipt.json', '.harness/bootstrap-receipt.json'):
            data = (self.project / rel).read_text()
            self.assertNotIn('작가님', data)
            self.assertNotIn('persona.json', data)
        self.assertIn('persona.py', (self.project / 'AGENTS.md').read_text())
        self.assertEqual(install.install(self.project), [])
        self.assertEqual(self.call('--lead-name', '모아')['user_title'], '작가님')
        self.assertEqual(install.install(self.project), [])
        self.assertEqual(self.call()['lead_name_ko'], '모아')

    def test_priority_reset_and_defaults(self):
        install.install(self.project)
        self.assertEqual(self.call(), persona.DEFAULTS)
        self.call('--scope', 'user', '--lead-name', '솔', '--user-title', '선생님')
        self.assertEqual(self.call('--user-title', '편집장님'),
                         {'lead_name_ko': '솔', 'user_title': '편집장님'})
        with patch.dict(os.environ, JU_LEAD_NAME='민', JU_USER_TITLE='기획자님'):
            self.assertEqual(self.call(), {'lead_name_ko': '민', 'user_title': '기획자님'})
        self.assertEqual(self.call('--reset')['user_title'], '선생님')
        self.assertEqual(self.call('--scope', 'user', '--reset'), persona.DEFAULTS)

    def test_linked_codex_home(self):
        home = Path(os.environ['CODEX_HOME'])
        home.symlink_to(self.project.parent / 'real-home', target_is_directory=True)
        home.resolve().mkdir()
        install.install(self.project)
        self.call('--scope', 'user', '--lead-name', '솔')
        self.assertEqual(self.call()['lead_name_ko'], '솔')

    def test_tracked_settings_are_preserved(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.project, check=True)
        install.install(self.project, lead_name='모아')
        subprocess.run(['git', 'add', '-f', '.harness/persona.json'], cwd=self.project, check=True)
        before = self.file.read_bytes()
        with self.assertRaises(ValueError):
            install.install(self.project, user_title='작가님')
        self.assertEqual(self.file.read_bytes(), before)

    def test_invalid_values_and_existing_data(self):
        for value in ['a\nb', '<tag>', ' ', '가'*21]:
            with self.assertRaises(ValueError):
                install.install(self.project, lead_name=value)
        self.assertEqual(list(self.project.iterdir()), [])
        self.file.parent.mkdir()
        self.file.write_text('broken')
        with self.assertRaises(ValueError):
            install.install(self.project, user_title='선생님')
        self.assertEqual(self.file.read_text(), 'broken')
        self.file.unlink()
        self.file.symlink_to(self.project.parent / 'outside')
        with self.assertRaises(ValueError):
            install.install(self.project, lead_name='하루')
        self.assertFalse((self.project.parent / 'outside').exists())
