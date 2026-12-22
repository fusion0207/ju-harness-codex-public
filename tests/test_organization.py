import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
import zipfile
from unittest.mock import patch
import io
from contextlib import redirect_stderr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import watch
import cross_codex
import dist_gpt
import install_global
import launch_codex
import handoff
import install
import sync_organization
import cross_claude


class OrganizationTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((ROOT / '.codex/organization.json').read_text())

    def test_complete_source_counts_and_names(self):
        self.assertEqual(len(self.manifest['source_skills']), 70)
        self.assertEqual(len(self.manifest['source_roles']), 75)
        self.assertEqual(len(self.manifest['teams']), 11)
        self.assertEqual(self.manifest['names']['chief'], '실장')
        self.assertEqual(self.manifest['names']['chief-strategist'], '찰리')
        self.assertEqual(self.manifest['names']['chief-external'], '다리오')
        self.assertEqual(self.manifest['names']['chief-verifier-detail'], '리처드')
        self.assertEqual(self.manifest['names']['chief-verifier-final'], '그레이스')

    def test_latest_upstream_additions_and_directional_external_names(self):
        self.assertEqual(self.manifest['source_commit'], '445db74ac47d38a2ff102d32d8ef0bfc2e6805da')
        self.assertIn('handoff', self.manifest['source_skills'])
        role = tomllib.loads((ROOT / '.codex/agents/webdev-runner.toml').read_text())
        self.assertEqual(role['sandbox_mode'], 'workspace-write')
        self.assertIn('판단하지 않는다', role['developer_instructions'])
        self.assertEqual(self.manifest['external_review']['claude_to_codex']['nickname'], '샘')
        self.assertEqual(self.manifest['external_review']['codex_to_claude']['nickname'], '다리오')
        source = (ROOT / '.codex/ju-source/skills/chief/SKILL.md').read_text()
        self.assertIn('샘', source)

    def test_dario_claude_prompt_and_isolation_with_fixture_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            cli = Path(folder) / 'claude-fixture'
            capture = Path(folder) / 'prompt.txt'
            cli.write_text('#!' + sys.executable + '\nimport json,sys\n'
                           + f'from pathlib import Path\nPath({str(capture)!r}).write_text(sys.stdin.read())\n'
                           + 'print(json.dumps({"structured_output": {"verdict":"APPROVE",'
                           '"summary":"fixture only", "findings":[], "limitations":["no live model"]}}))\n')
            cli.chmod(0o755)
            result = cross_claude.run(str(cli), 'test packet', 'advice', None, 5)
            self.assertEqual(result['verdict'], 'APPROVE')
            self.assertIn('다리오(Dario)', capture.read_text())
            self.assertIn('재귀 외주 금지', capture.read_text())
            args = cross_claude.command(str(cli))
            self.assertEqual(args[args.index('--tools') + 1], '')
            self.assertIn('--no-session-persistence', args)

    def test_source_bytes_and_all_runtime_entrypoints(self):
        aliases = self.manifest['source_path_aliases']
        for name, digest in self.manifest['source_files'].items():
            p = ROOT / '.codex/ju-source' / aliases.get(name, name)
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), digest, name)
        for name in self.manifest['source_skills']:
            entry = ROOT / '.agents/skills' / name / 'SKILL.md'
            self.assertTrue(entry.exists())
            self.assertIn(f'.codex/ju-source/skills/{name}/SKILL.md', entry.read_text())

    def test_each_role_keeps_entire_source_body_and_permissions(self):
        for row in self.manifest['source_roles']:
            name = row['source_name']
            source = ROOT / '.codex/ju-source/agents' / (name + '.md')
            _, body = sync_organization.fields(source.read_text())
            role = tomllib.loads((ROOT / '.codex/agents' / (name + '.toml')).read_text())
            self.assertIn(body, role['developer_instructions'])
            self.assertEqual(role['name'], row['native_name'])
            self.assertEqual(role['sandbox_mode'], row['sandbox'])
            self.assertNotIn('model', role)
        for name in sync_organization.TEAMS:
            self.assertTrue((ROOT / '.codex/agents' / (name + '.toml')).exists())

    def test_generated_files_have_no_drift(self):
        for path, content in sync_organization.generate().items():
            self.assertEqual(path.read_bytes(), content, str(path))

    def test_gpt_contains_every_skill_and_role(self):
        with tempfile.TemporaryDirectory() as folder:
            payload = dist_gpt.build(Path(folder))
            all_text = '\n'.join(payload.values())
            for name in self.manifest['source_skills']:
                self.assertIn(f'FILE: skills/{name}/SKILL.md ---', all_text)
            for row in self.manifest['source_roles']:
                self.assertIn(f"FILE: agents/{row['source_name']}.md ---", all_text)
            with zipfile.ZipFile(Path(folder) / 'chief-gpt.zip') as archive:
                self.assertEqual(set(archive.namelist()), set(payload))
            self.assertIn('독립 검증', payload['GPT_INSTRUCTIONS.md'])


class GlobalTests(unittest.TestCase):
    def fake_binary(self, folder):
        p = Path(folder) / 'real-codex'
        p.write_text('#!/usr/bin/env python3\nimport json,sys\nprint(json.dumps(sys.argv[1:]))\n')
        p.chmod(0o755)
        return p

    def test_ancestor_repeatable_preserves_instructions(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            binary = self.fake_binary(folder)
            (root / 'AGENTS.md').write_text('User rule\n')
            self.assertTrue(install_global.install('ancestor', root, root / 'bin', binary))
            self.assertEqual(install_global.install('ancestor', root, root / 'bin', binary), [])
            text = (root / 'AGENTS.md').read_text()
            self.assertIn('User rule', text)
            self.assertIn('실장(chief)', text)
            self.assertIn('별도 스킬 호출을 요구하지', text)

    def test_user_install_all_skills_visible_without_project_setup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            binary = self.fake_binary(folder)
            install_global.install('user', root, root / 'bin', binary)
            self.assertTrue((root / '.codex/AGENTS.md').exists())
            for name in json.loads((ROOT / '.codex/organization.json').read_text())['source_skills']:
                self.assertTrue((root / '.agents/skills' / name / 'SKILL.md').exists())
            self.assertEqual(install_global.install('user', root, root / 'bin', binary), [])

    def test_global_wrapper_uses_installing_python_when_default_python_is_unusable(self):
        with tempfile.TemporaryDirectory(prefix='ju mac test ') as folder:
            root = Path(folder)
            binary = root / 'actual-codex'
            binary.write_text('#!/bin/sh\nprintf "actual-cli\\n"\n')
            binary.chmod(0o755)
            directory = root / 'bin'
            install_global.install('user', root, directory, binary)
            wrong = directory / 'python3'
            wrong.write_text('#!/bin/sh\nexit 99\n')
            wrong.chmod(0o755)
            result = subprocess.run([str(directory / 'codex'), '--version'], capture_output=True, text=True,
                                    env={**os.environ, 'PATH': str(directory) + ':/usr/bin:/bin'})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), 'actual-cli')

    def test_global_conflict_before_any_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            binary = self.fake_binary(folder)
            (root / '.agents/skills/chief').mkdir(parents=True)
            with self.assertRaises(ValueError):
                install_global.install('user', root, root / 'bin', binary)
            self.assertFalse((root / '.codex/AGENTS.md').exists())

    def test_launcher_bootstraps_before_actual_cli_and_preserves_arguments(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            project = root / 'project'
            project.mkdir()
            subprocess.run(['git', '-C', str(project), 'init', '-q'], check=True)
            binary = self.fake_binary(folder)
            args = ['-C', str(project), 'continue work']
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/launch_codex.py'), str(binary), *args],
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), args)
            self.assertTrue((project / '.codex/agents/chief-strategist.toml').exists())
            self.assertTrue((project / '.codex/ju-source/skills/chief/SKILL.md').exists())
            self.assertIn('실장', (project / 'AGENTS.md').read_text())

    def test_admin_commands_and_help_do_not_bootstrap(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            subprocess.run(['git', '-C', str(root), 'init', '-q'], check=True)
            for args in (['--version'], ['login'], ['--config', 'x=y', 'doctor'], ['--help']):
                self.assertIsNone(launch_codex.target_for(args, root))
            self.assertFalse((root / '.codex').exists())

    def test_source_checkout_launch_does_not_create_duplicate_installed_helpers(self):
        with tempfile.TemporaryDirectory() as folder:
            binary = self.fake_binary(folder)
            helper = ROOT / '.agents/skills/ju-orchestrator/scripts/handoff.py'
            before = helper.exists()
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/launch_codex.py'),
                                     str(binary), '-C', str(ROOT), 'work'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), ['-C', str(ROOT), 'work'])
            self.assertEqual(helper.exists(), before)

    def test_first_bootstrap_accepts_exact_handoff_but_rejects_modified_setup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            subprocess.run(['git', '-C', str(root), 'init', '-q'], check=True)
            subprocess.run(['git', '-C', str(root), 'config', 'user.name', 'Test'], check=True)
            subprocess.run(['git', '-C', str(root), 'config', 'user.email', 'test@example.invalid'], check=True)
            (root / 'app.txt').write_text('committed application')
            subprocess.run(['git', '-C', str(root), 'add', 'app.txt'], check=True)
            subprocess.run(['git', '-C', str(root), 'commit', '-qm', 'fixture'], check=True)
            baton = handoff.create(root, {'goal': 'continue', 'next_steps': [], 'constraints': [],
                                          'checks': [], 'open_issues': []}, 'codex')
            install.install(root)
            self.assertFalse(handoff.validate(root, baton)['dirty'])
            self.assertTrue(handoff.state(root)['verified_bootstrap_files'])
            (root / '.codex/agents/chief-strategist.toml').write_text('user modification')
            with self.assertRaises(ValueError):
                handoff.validate(root, baton)

    def test_bootstrap_does_not_hide_existing_user_instruction_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            subprocess.run(['git', '-C', str(root), 'init', '-q'], check=True)
            subprocess.run(['git', '-C', str(root), 'config', 'user.name', 'Test'], check=True)
            subprocess.run(['git', '-C', str(root), 'config', 'user.email', 'test@example.invalid'], check=True)
            (root / 'AGENTS.md').write_text('committed rule')
            subprocess.run(['git', '-C', str(root), 'add', '.'], check=True)
            subprocess.run(['git', '-C', str(root), 'commit', '-qm', 'fixture'], check=True)
            (root / 'AGENTS.md').write_text('uncommitted user rule')
            install.install(root)
            self.assertTrue(handoff.state(root)['dirty'])

    def test_staged_user_change_is_not_hidden_by_matching_working_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            subprocess.run(['git', '-C', str(root), 'init', '-q'], check=True)
            subprocess.run(['git', '-C', str(root), 'config', 'user.name', 'Test'], check=True)
            subprocess.run(['git', '-C', str(root), 'config', 'user.email', 'test@example.invalid'], check=True)
            (root / 'app.txt').write_text('application')
            subprocess.run(['git', '-C', str(root), 'add', '.'], check=True)
            subprocess.run(['git', '-C', str(root), 'commit', '-qm', 'fixture'], check=True)
            install.install(root)
            role = root / '.codex/agents/chief-strategist.toml'
            generated = role.read_bytes()
            role.write_text('staged user edit')
            subprocess.run(['git', '-C', str(root), 'add', str(role)], check=True)
            role.write_bytes(generated)
            self.assertTrue(handoff.state(root)['dirty'])


if __name__ == '__main__':
    unittest.main()


class UpdateTests(unittest.TestCase):
    def test_native_binary_in_local_bin_preserved_and_wrapper_rediscovered(self):
        with tempfile.TemporaryDirectory(prefix='ju mac ') as folder:
            root = Path(folder)
            actual = root / '.local/bin/codex'
            actual.parent.mkdir(parents=True)
            actual.write_text('#!/bin/sh\nprintf "codex-cli-test\\n"\n')
            actual.chmod(0o755)
            before = actual.read_bytes()
            managed = root / '.local/share/ju-harness/bin'
            with patch.dict(os.environ, {'PATH': '/usr/bin:/bin'}):
                self.assertEqual(install_global.find_binary(root), actual.resolve())
            install_global.install('user', root, managed, actual)
            with patch.dict(os.environ, {'PATH': str(managed)}):
                self.assertEqual(install_global.find_binary(root), actual.resolve())
                self.assertEqual(install_global.install('user', root, managed, install_global.find_binary(root)), [])
            self.assertEqual(actual.read_bytes(), before)


    def fake_cli(self, folder, mode):
        cli = Path(folder) / 'codex'
        cli.write_text('#!' + sys.executable + '\n' +
                       'import sys,json,time\nfrom pathlib import Path\n' +
                       'sys.stdin.read()\n' +
                       ('time.sleep(5)\n' if mode == 'timeout' else '') +
                       'sys.stderr.write("diagnostic " * 20000)\n' +
                       'print(json.dumps({"type":"turn.completed","usage":{"input_tokens":12}}), flush=True)\n' +
                       ('Path(sys.argv[sys.argv.index("-o")+1]).write_text(json.dumps({"verdict":"APPROVE","summary":"fixture only","findings":[],"limitations":[]}))\n' if mode == 'success' else ''))
        cli.chmod(0o755)
        return cli

    def test_streaming_review_drains_pipes_and_requires_real_verdict(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stderr(io.StringIO()):
            result = cross_codex.run(self.fake_cli(folder, 'success'), 'fixture', 'review', None, 'xhigh', 3)
            self.assertEqual(result['verdict'], 'APPROVE')
            self.assertEqual(result['events_received'], 1)
            with self.assertRaises((ValueError, OSError)):
                cross_codex.run(self.fake_cli(folder, 'empty'), 'fixture', 'review', None, 'xhigh', 3)

    def test_review_timeout_kills_process_and_cannot_approve(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(ValueError, 'timeout'):
                cross_codex.run(self.fake_cli(folder, 'timeout'), 'fixture', 'review', None, 'xhigh', .1, .03)

    def test_independent_review_disables_second_team_and_project_intake(self):
        args = cross_codex.command('/actual/codex', 'schema.json', 'result.json', 'xhigh')
        self.assertIn('read-only', args)
        self.assertIn('project_doc_max_bytes=0', args)
        self.assertEqual(args[args.index('--disable') + 1], 'multi_agent')
        self.assertNotIn('--model', args)


class WatchTests(unittest.TestCase):
    def test_native_command_and_role_normalization(self):
        data = watch.normalize({'tool_name': 'functions.exec_command', 'agent_type': 'audit_lead',
                                'tool_input': {'cmd': 'npm test'},
                                'tool_response': 'Process exited with code 1'})
        self.assertEqual(data['tool_name'], 'Bash')
        self.assertEqual(data['agent_type'], 'audit-lead')
        self.assertEqual(data['tool_input']['command'], 'npm test')
        self.assertEqual(data['tool_response']['exit_code'], 1)

    def test_native_watch_blocks_repeated_failure_and_over_budget(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            event = {'cwd': str(root), 'session_id': 'fixture', 'tool_name': 'exec_command',
                     'agent_id': 'real-fixture-id', 'agent_type': 'audit_security',
                     'tool_input': {'cmd': 'npm test'}, 'tool_response': {'exit_code': 1}}
            def invoke(phase):
                r = subprocess.run([sys.executable, str(ROOT / 'scripts/watch.py'), phase],
                                   input=json.dumps(event), capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                return json.loads(r.stdout) if r.stdout else {}
            for _ in range(5): invoke('post')
            result = invoke('pre')
            self.assertEqual(result['hookSpecificOutput']['permissionDecision'], 'deny')
            state = root / '.harness/watch/fixture.json'
            saved = json.loads(state.read_text())
            saved['fails'] = {}
            saved['agents'] = {'real-fixture-id': {'type': 'audit-security',
                               'first': '2000-01-01T00:00:00+09:00', 'warned': False}}
            state.write_text(json.dumps(saved))
            self.assertIn('자동 연장', invoke('pre')['systemMessage'])
            self.assertEqual(invoke('pre')['hookSpecificOutput']['permissionDecision'], 'deny')

    def test_hook_install_preserves_other_hooks_model_and_trust(self):
        prior = 'model = "user-model"\n[[hooks.Stop]]\n[[hooks.Stop.hooks]]\ntype = "command"\ncommand = "user-stop"\n'
        merged = install_global.watch_config(prior)
        parsed = tomllib.loads(merged)
        self.assertEqual(parsed['model'], 'user-model')
        self.assertEqual(parsed['hooks']['Stop'][0]['hooks'][0]['command'], 'user-stop')
        self.assertIn('PreToolUse', parsed['hooks'])
        self.assertNotIn('state', parsed['hooks'])
        self.assertEqual(install_global.watch_config(merged), merged)


class ReviewContractTests(unittest.TestCase):
    def test_tool_event_invalidates_packet_review(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stderr(io.StringIO()):
            cli = Path(folder) / 'tool-codex'
            cli.write_text('#!' + sys.executable + '\nimport json,sys,time\nsys.stdin.read()\n' +
                           'print(json.dumps({"type":"item.started","item":{"type":"command_execution"}}), flush=True)\ntime.sleep(5)\n')
            cli.chmod(0o755)
            with self.assertRaisesRegex(ValueError, 'attempted a tool'):
                cross_codex.run(cli, 'fixture', 'review', None, 'xhigh', 2)

    def test_known_global_instruction_upgrade_preserves_user_rules(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cli = root / 'real-codex'
            cli.write_text('#!/bin/sh\nexit 0\n');cli.chmod(0o755)
            install_global.install('user', root, root / 'bin', cli)
            path = root / '.codex/AGENTS.md'
            text = path.read_text()
            old = text.replace('원천 75개 역할·70개 스킬', '원천 74개 역할·69개 스킬').replace(
                '찰리·다리오·리처드·그레이스', '찰리·샘·리처드·그레이스').replace(
                'Codex 외주실장 다리오는 Claude MAX 기존 로그인, Claude 메인의 샘은 Codex다.',
                '샘은 로컬 Claude MAX 기존 로그인.')
            path.write_text('User instruction\n' + old)
            install_global.install('user', root, root / 'bin', cli)
            self.assertTrue(path.read_text().startswith('User instruction\n'))
            self.assertIn('원천 75개 역할', path.read_text())
            self.assertIn('다리오', path.read_text())
            # The behavioral progress block was also shipped with the 63-role inventory.
            path.write_text('User instruction\n' + old.replace('원천 74개 역할', '원천 63개 역할'))
            install_global.install('user', root, root / 'bin', cli)
            self.assertTrue(path.read_text().startswith('User instruction\n'))
            self.assertIn('원천 75개 역할·70개 스킬', path.read_text())
            self.assertIn('다리오', path.read_text())
