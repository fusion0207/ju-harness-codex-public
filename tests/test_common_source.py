import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import install


class CommonSourceTests(unittest.TestCase):
    def test_project_ownership(self):
        manifest = json.loads((ROOT / '.codex/organization.json').read_text())
        for team in manifest['teams']:
            entry = ROOT / '.agents/skills' / team / 'SKILL.md'
            self.assertIn(f'.harness/team-refs/{team}.md', entry.read_text())
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            paths = ['.harness/team-refs/cost-team.md', '.harness/project.json',
                     'CLAUDE.md', 'scripts/review-packet.sh', 'scripts/codex-review.sh']
            for rel in paths:
                path = project / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('local')
            install.install(project)
            self.assertEqual(install.install(project), [])
            for rel in paths:
                self.assertEqual((project / rel).read_text(), 'local')

    def test_verifiers(self):
        data = json.loads((ROOT / '.codex/organization.json').read_text())
        for role in ['chief-verifier-detail', 'chief-verifier-final']:
            self.assertTrue((ROOT / '.codex/agents' / (role + '.toml')).is_file())
            self.assertIn(role, data['names'])

    def test_cli_seat_and_intake(self):
        manifest = json.loads((ROOT / '.codex/organization.json').read_text())
        roles = {r['source_name'] for r in manifest['source_roles']}
        self.assertNotIn('chief-external', roles)
        self.assertNotIn('chief-external', roles)
        self.assertEqual(manifest['names']['chief-external'], '다리오')
        for key, nickname, script in [('claude_to_codex', '샘', 'cross_codex.py'),
                                      ('codex_to_claude', '다리오', 'cross_claude.py')]:
            seat = manifest['external_review'][key]
            self.assertEqual((seat['nickname'], seat['entrypoint']), (nickname, script))
            self.assertTrue((ROOT / 'scripts' / script).is_file())
        entry = (ROOT / '.agents/skills/chief/SKILL.md').read_text()
        self.assertIn('## 자동 접수', entry)
        self.assertTrue((ROOT / '.agents/skills/chief/references/codex-core.md').is_file())

    def test_receipt_path_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / '.harness').mkdir()
            for rel in ['../outside', '/outside']:
                (root / '.harness/install-receipt.json').write_text(json.dumps({'files': {rel: 'x'}}))
                with self.assertRaisesRegex(ValueError, 'Invalid install receipt path'):
                    install.install(root)
                self.assertFalse((root / 'AGENTS.md').exists())
