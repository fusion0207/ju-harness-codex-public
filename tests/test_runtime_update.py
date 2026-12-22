"""최신 원천의 Codex 실행·설정 보존·실패 경로 회귀 검사."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import install
import install_global
import loop
import risk_tier


class CodeLoopTests(unittest.TestCase):
    def invoke(self, path, rev='r1', tier='T2', lane='cross', *args):
        argv = ['loop.py', '--file', str(path), '--revision', rev, '--tier', tier, '--lane', lane, *args]
        with patch.object(sys, 'argv', argv), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return loop.main()

    def test_low_does_not_block_but_is_retained_and_stale_approval_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'loop.json'
            self.assertEqual(self.invoke(path, 'r1', 'T2', 'cross', 'add', '--reviewer', 'fixture',
                                         '--verdict', 'APPROVE', '--checks-passed', '--low', 'LOW-1'), 0)
            self.assertEqual(loop.load(path)['rounds'][0]['severity']['low'], ['LOW-1'])
            self.assertEqual(self.invoke(path, 'r2', 'T2', 'cross', 'check'), 2)

    def test_round_cap_cannot_be_increased_and_failed_append_preserves_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'loop.json'
            for rev, findings in [('r1', ['A', 'B', 'C']), ('r2', ['D', 'E'])]:
                extra = [arg for finding in findings for arg in ['--high', finding]]
                result = self.invoke(path, rev, 'T2', 'cross', '--limit', '99', 'add', '--reviewer', 'fixture',
                                     '--verdict', 'REQUEST_CHANGES', *extra)
            self.assertEqual(result, 5)
            before = path.read_bytes()
            self.assertEqual(self.invoke(path, 'r3', 'T2', 'cross', '--limit', '99', 'add', '--reviewer', 'fixture',
                                         '--verdict', 'APPROVE', '--checks-passed'), 2)
            self.assertEqual(path.read_bytes(), before)

    def test_v1_is_separate_and_has_one_round(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'v1.json'
            self.assertEqual(self.invoke(path, 'r1', 'T2c', 'v1', 'add', '--reviewer', 'fixture',
                                         '--verdict', 'REQUEST_CHANGES', '--high', 'AUTH-1'), 5)
            before = path.read_bytes()
            self.assertEqual(self.invoke(path, 'r1', 'T2c', 'cross', 'check'), 2)
            self.assertEqual(path.read_bytes(), before)

    def test_medium_blocks_approval_and_missing_checks_stay_unverified(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'loop.json'
            self.assertEqual(self.invoke(path, 'r1', 'T1', 'cross', 'add', '--reviewer', 'fixture',
                                         '--verdict', 'APPROVE', '--checks-passed', '--medium', 'M-1'), 2)
            self.assertFalse(path.exists())
            self.assertEqual(self.invoke(path, 'r1', 'T1', 'cross', 'add', '--reviewer', 'fixture',
                                         '--verdict', 'APPROVE'), 2)

    def test_legacy_ledger_cannot_be_relabelled(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'loop.json'
            path.write_text(json.dumps({'schema': 1, 'rounds': [{'revision': 'r1', 'verdict': 'UNVERIFIED',
                                                                  'findings': [], 'checks_passed': False}]}))
            before = path.read_bytes()
            self.assertEqual(self.invoke(path, 'r1', 'T2', 'cross', 'check'), 2)
            self.assertEqual(path.read_bytes(), before)

    def test_v1_medium_is_advisory_but_cross_medium_still_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'v1.json'
            self.assertEqual(self.invoke(path, 'r1', 'T2c', 'v1', 'add', '--reviewer', 'fixture',
                                         '--verdict', 'APPROVE', '--checks-passed', '--medium', 'M-NOTE'), 0)
            state = loop.load(path)
            self.assertEqual(state['rounds'][0]['severity']['medium'], ['M-NOTE'])
            self.assertEqual(state['rounds'][0]['findings'], [])
            self.assertEqual(self.invoke(Path(tmp) / 'cross.json', 'r1', 'T2c', 'cross', 'add',
                                         '--reviewer', 'fixture', '--verdict', 'APPROVE',
                                         '--checks-passed', '--medium', 'M-NOTE'), 2)

    def test_old_v1_ledger_keeps_its_stricter_threshold(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'v1.json'
            state = {'schema': 2, 'tier': 'T2c', 'lane': 'v1', 'rounds': [{
                'revision': 'r1', 'reviewer': 'fixture', 'verdict': 'APPROVE', 'checks_passed': True,
                'findings': ['M-1'], 'severity': {'high': [], 'medium': ['M-1'], 'low': []}}]}
            path.write_text(json.dumps(state));before=path.read_bytes()
            self.assertEqual(self.invoke(path, 'r1', 'T2c', 'v1', 'check'), 2)
            self.assertEqual(path.read_bytes(), before)


class RiskTests(unittest.TestCase):
    def git(self, root, *args):
        return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.PIPE).decode().strip()

    def init(self, root):
        for args in [('init', '-q'), ('config', 'user.email', 'fixture@example.invalid'), ('config', 'user.name', 'fixture')]:
            self.git(root, *args)
        (root / 'base.txt').write_text('base')
        self.git(root, 'add', '.')
        self.git(root, 'commit', '-qm', 'fixture')

    def test_auth_directories_are_critical_but_documents_are_t0(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = risk_tier.classify(Path(tmp), ['src/auth/route.py', 'docs/auth.md', 'src/page.tsx'])
            self.assertEqual([r['tier'] for r in data['files']], ['T2c', 'T0', 'T1'])
            self.assertEqual(data['verification']['gate'], 'v1')
            self.assertFalse(data['verification']['v2'])

    def test_range_and_staged_sql_use_reviewed_blobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); self.init(root)
            path = root / 'db/migrations/001.sql'; path.parent.mkdir(parents=True)
            path.write_text('DROP TABLE salaries;')
            self.git(root, 'add', '.')
            path.write_text('SELECT 1;')
            self.assertEqual(risk_tier.classify(root, ['db/migrations/001.sql'], staged=True)['tier'], 'T2c')
            self.git(root, 'commit', '-qm', 'destructive fixture')
            self.assertEqual(risk_tier.classify(root, ['db/migrations/001.sql'], 'HEAD~1..HEAD')['tier'], 'T2c')

    def test_invalid_range_or_config_never_reports_t0(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); self.init(root)
            with self.assertRaises(ValueError):
                risk_tier.main(['--repo', tmp, '--range', 'missing..HEAD', '--json'])
            with self.assertRaises(ValueError):
                risk_tier.main(['--repo', tmp, '--range=--no-index..HEAD', '--json'])
            path = root / '.harness/risk-tiers.json'; path.parent.mkdir()
            path.write_text('{"T2c":"broken"}')
            with self.assertRaises(ValueError):
                risk_tier.classify(root, ['src/auth/route.py'])

    def test_untracked_files_are_included(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); self.init(root)
            (root / 'auth.py').write_text('new untracked authentication')
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(risk_tier.main(['--repo', tmp, '--json']), 0)
            self.assertEqual(json.loads(output.getvalue())['tier'], 'T2c')


class InstallationUpdateTests(unittest.TestCase):


    def test_missing_previous_cli_is_replaced_from_existing_path_with_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); old=root/'old-cli';old.write_text('#!/bin/sh\nexit 0\n');old.chmod(0o755)
            managed=root/'managed';install_global.install('user', root, managed, old)
            before=(managed/'codex').read_bytes();old.unlink()
            native=root/'native/codex';native.parent.mkdir();native.write_text('#!/bin/sh\nexit 0\n');native.chmod(0o755)
            with patch.dict(os.environ, {'PATH':str(managed)+os.pathsep+str(native.parent)}):
                self.assertEqual(install_global.find_binary(root), native.resolve())
                install_global.install('user', root, managed, install_global.find_binary(root))
            self.assertEqual(install_global.actual_binary(managed/'codex'), native.resolve())
            self.assertIn(before,[p.read_bytes() for p in (root/'.local/share/ju-harness/backups').rglob('codex')])

    def test_extra_launcher_commands_are_preserved_as_user_edits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);cli=root/'real';cli.write_text('#!/bin/sh\nexit 0\n');cli.chmod(0o755)
            install_global.install('user',root,root/'bin',cli)
            launcher=root/'bin/codex';launcher.write_text(launcher.read_text()+'echo user-edit\n')
            before=launcher.read_bytes()
            with self.assertRaises(ValueError):
                install_global.install('user',root,root/'bin',cli)
            self.assertEqual(launcher.read_bytes(),before)

    def test_mac_setup_option_wiring_and_dry_run_with_fixture_cli(self):
        # Darwin 이름·검사 실행기·CLI만 모형이다. Mac 실측/실제 모델 검증으로 보고하지 않는다.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);fakebin=root/'fake-bin';fakebin.mkdir()
            uname=fakebin/'uname';uname.write_text('#!/bin/sh\necho Darwin\n');uname.chmod(0o755)
            log=root/'runner.jsonl'
            python=fakebin/'python3.13'
            python.write_text('#!'+sys.executable+'\nimport json,os,sys\nfrom pathlib import Path\n'
                f'with Path({str(log)!r}).open("a") as f: f.write(json.dumps([sys.argv[1:],os.environ.get("TMPDIR")])+"\\n")\n'
                'if sys.argv[1:3]==["-m","unittest"]: sys.exit(0)\n'
                f'os.execv({sys.executable!r},[{sys.executable!r},*sys.argv[1:]])\n')
            python.chmod(0o755)
            actual=root/'actual-codex';actual.write_text('#!/bin/sh\necho "ChatGPT fixture CLI"\n');actual.chmod(0o755)
            real_tmp=root/'real-tmp';real_tmp.mkdir();alias=root/'tmp-alias';alias.symlink_to(real_tmp,target_is_directory=True)
            home=root/'user';home.mkdir();config=home/'custom-codex';config.mkdir()
            settings='model="preserve-me"\n[features]\nhooks=false\n';(config/'config.toml').write_text(settings)
            managed=home/'custom-bin'
            env={**os.environ,'PATH':str(fakebin)+os.pathsep+os.environ['PATH'],'TMPDIR':str(alias)}
            args=['bash',str(ROOT/'scripts/setup_mac.sh'),'--location',str(home),'--bin-dir',str(managed),
                  '--codex-home',str(config),'--codex',str(actual)]
            preview=subprocess.run([*args,'--dry-run'],cwd=ROOT,env=env,capture_output=True,text=True)
            self.assertEqual(preview.returncode,0,preview.stdout+preview.stderr)
            self.assertFalse(managed.exists())
            self.assertEqual((config/'config.toml').read_text(),settings)
            calls=[json.loads(line) for line in log.read_text().splitlines()]
            self.assertFalse(any('scripts/doctor.py' in args for args,_ in calls))
            self.assertTrue(any(args[:2]==['-m','unittest'] and temp==str(real_tmp.resolve()) for args,temp in calls))
            result=subprocess.run(args,cwd=ROOT,env=env,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertTrue((managed/'codex').is_file())
            self.assertIn('"global_chief_instructions": true',result.stdout)
            self.assertEqual(tomllib.loads((config/'config.toml').read_text())['model'],'preserve-me')


    def test_edited_global_block_rejects_entire_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp); cli = home / 'real'; cli.write_text('#!/bin/sh\nexit 0\n'); cli.chmod(0o755)
            config = home / '.codex'; config.mkdir()
            path = config / 'AGENTS.md'
            path.write_text('<!-- ju-global:start -->\nUser modified managed block\n<!-- ju-global:end -->')
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                install_global.install('user', home, home / 'bin', cli)
            self.assertEqual(path.read_bytes(), before)
            self.assertFalse((home / 'bin').exists())

    def test_installed_helpers_search_without_claude_cache_and_record_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp); install.install(project)
            docs = project / 'docs/knowledge'; docs.mkdir(parents=True)
            (docs / 'rules.md').write_text('# 검사\n\n## 검색 초기화\n검색창을 비우면 전체 목록을 표시한다.\n')
            helper = project / '.agents/skills/ju-orchestrator/scripts'
            result = subprocess.run([sys.executable, str(helper / 'kb_search.py'), '--json', '검색 초기화'],
                                    cwd=project, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)[0]['line'], 3)
            self.assertTrue(list((project / '.harness/cache/kb').glob('*.sqlite')))
            for action in ('start', 'end', 'show'):
                args = [sys.executable, str(helper / 'stage_time.py'), '--dir', tmp, action]
                if action != 'show': args += ['qa']
                self.assertEqual(subprocess.run(args, cwd=project, capture_output=True).returncode, 0)
            self.assertEqual(install.install(project), [])


    def test_python_path_upgrade_preserves_unrelated_hooks_and_backs_up_launcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); cli = root / 'real'; cli.write_text('#!/bin/sh\nexit 0\n'); cli.chmod(0o755)
            install_global.install('user', root, root / 'bin', cli)
            launcher = root / 'bin/codex'
            old_launcher = launcher.read_text().replace(sys.executable, '/old/managed/python3.12')
            launcher.write_text(old_launcher)
            config = root / '.codex/config.toml'
            old_config = config.read_text().replace(sys.executable, '/old/managed/python3.12')
            config.write_text(old_config)
            install_global.install('user', root, root / 'bin', cli)
            self.assertNotIn('/old/managed/python3.12', config.read_text())
            self.assertIn(old_launcher.encode(), [p.read_bytes() for p in (root / '.local/share/ju-harness/backups').rglob('codex')])
            self.assertIn(old_config.encode(), [p.read_bytes() for p in (root / '.local/share/ju-harness/backups').rglob('config.toml')])

    def test_watch_user_edit_is_never_replaced_as_python_upgrade(self):
        current = install_global.watch_config('model="user-model"\n')
        edited = current.replace('timeout = 5', 'timeout = 99')
        with self.assertRaises(ValueError):
            install_global.watch_config(edited)



if __name__ == '__main__':
    unittest.main()
