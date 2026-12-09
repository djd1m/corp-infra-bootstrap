"""Pure/fault checks for a fresh-only apt boundary; never installs packages."""
import importlib.util
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('worker_docker', ROOT / 'scripts/worker-docker-plan.py')
P = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(P)
EXPECTED = {name: '5:1.2.3-1~ubuntu.24.04~noble' for name in P.PACKAGES}
PINS = [name + '=' + version for name, version in EXPECTED.items()]


def simulation():
    return '\n'.join(['Reading package lists...',
        '0 upgraded, 5 newly installed, 0 to remove and 19 not upgraded.'] +
        ['Inst ' + name + ' (' + version + ' Docker CE:noble [amd64])' for name, version in EXPECTED.items()] +
        ['Conf ' + name + ' (' + version + ' Docker CE:noble [amd64])' for name, version in EXPECTED.items()])


def hook():
    return 'VERSION 2\nAPT::Architecture=amd64\n\n' + '\n'.join(
        name + ' - < ' + version + ' /var/cache/apt/archives/' + name + '.deb\n' +
        name + ' - < ' + version + ' **CONFIGURE**' for name, version in EXPECTED.items())


class Plan(unittest.TestCase):
    def test_exact_five_unique_versions(self):
        self.assertEqual(P.pins(PINS), EXPECTED)
        for args in [PINS[:-1], PINS + PINS[:1], PINS + ['openssh-server=1'],
                     [p.replace('=5:', '=x;touch ') for p in PINS]]:
            with self.subTest(args=args), self.assertRaises(P.Refuse):
                P.pins(args)

    def test_simulation_accepts_only_exact_new_five(self):
        P.simulation(simulation(), EXPECTED)
        for data in [simulation().replace('Inst docker-ce (', 'Inst docker-ce [1.0] ('),
                     simulation() + '\nRemv openssh-server [1.0]',
                     simulation() + '\nInst systemd (257 Ubuntu:noble [amd64])',
                     simulation().replace('0 upgraded,', '1 upgraded,'),
                     simulation().replace('5 newly installed', '6 newly installed'),
                     simulation().replace('Inst docker-ce (5:1.', 'Inst docker-ce (5:9.'),
                     simulation() + '\nConf docker-ce (5:1.2.3-1~ubuntu.24.04~noble)',
                     simulation().replace('Conf docker-ce ', 'Unsupported docker-ce ')]:
            with self.subTest(data=data), self.assertRaises(P.Refuse):
                P.simulation(data, EXPECTED)

    def test_final_hook_refuses_changed_final_transaction(self):
        P.hook(hook(), EXPECTED)
        for data in [hook().replace('VERSION 2', 'VERSION 3'),
                     hook().replace('docker-ce - < ', 'docker-ce 1.0 < '),
                     hook() + '\nopenssh-server 1 < 2 /x.deb',
                     hook().replace('docker-ce - < ', 'docker-ce - > '),
                     hook().replace('/var/cache/apt/archives/docker-ce.deb', '**REMOVE**'),
                     hook().replace('**CONFIGURE**', '**REMOVE**'),
                     hook() + '\n' + hook().splitlines()[-1],
                     hook().replace('5:1.2.3-', '5:9.2.3-')]:
            with self.subTest(data=data), self.assertRaises(P.Refuse):
                P.hook(data, EXPECTED)

    def test_current_parser_ignores_only_never_installed_rows(self):
        self.assertEqual(P.installed('curl\tii \t8.0\nunused\tun \t\n'), {'curl': ('ii ', '8.0')})
        with self.assertRaises(P.Refuse):
            P.installed('curl\tii \t8\ncurl\tii \t8\n')

    def test_prerequisite_or_existing_runtime_refuses(self):
        baseline = {p: ('ii ', '1') for p in P.PREREQUISITES}
        with patch.object(P, 'run', return_value=''), patch.object(P, 'trusted_file'), \
             patch.object(P, 'trusted_directory'), patch.object(P.os.path, 'lexists', return_value=False):
            self.assertEqual(P.preflight(baseline), baseline)
            for name in P.PREREQUISITES:
                value = dict(baseline); value.pop(name)
                with self.assertRaises(P.Refuse): P.preflight(value)
            for name in P.PACKAGES + P.CONFLICTS:
                for status in ('ii ', 'rc ', 'iU '):
                    value = dict(baseline); value[name] = (status, '1')
                    with self.assertRaises(P.Refuse): P.preflight(value)

    def test_pending_dpkg_refuses(self):
        with patch.object(P, 'run', return_value='pending package'), self.assertRaises(P.Refuse):
            P.preflight({p: ('ii ', '1') for p in P.PREREQUISITES})

    def test_pinned_public_key_primary_only(self):
        data = 'pub:-:4096:1:x::::::::\nfpr:::::::::' + P.FINGERPRINT + ':\nsub::::::::::\nfpr:::::::::OTHER:\n'
        P.key_fingerprint(data)
        for value in [data.replace(P.FINGERPRINT, 'OTHER'), data + data, '']:
            with self.assertRaises(P.Refuse): P.key_fingerprint(value)

    def test_cli_bad_simulation_fails_before_any_hook_or_apt(self):
        result = subprocess.run(['python3', '-I', '-B', str(ROOT/'scripts/worker-docker-plan.py'),
                                 'simulation', *PINS], input='invalid', text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn('invalid', result.stderr)

    def test_post_install_preserves_existing_package_versions(self):
        before = {'curl': ['ii ', '8.0']}
        expected = {**{k: tuple(v) for k,v in before.items()}, **{p: ('ii ', v) for p,v in EXPECTED.items()}}
        # Execute real main with pure subprocess/package reads replaced.
        for after, okay in [(expected, True), ({**expected, 'curl': ('ii ', '9.0')}, False),
                            ({**expected, 'new-unreviewed': ('ii ', '1')}, False)]:
            with patch('sys.argv', ['helper', 'verify', *PINS]), patch('sys.stdin', __import__('io').StringIO(json.dumps(before))), \
                 patch.object(P, 'current', return_value=after), patch.object(P, 'run', return_value=''):
                if okay: P.main()
                else:
                    with self.assertRaises(P.Refuse): P.main()

    def test_final_hook_checks_absence_again_before_dpkg(self):
        import io
        with patch('sys.argv', ['helper', 'hook', *PINS]), patch('sys.stdin', io.StringIO(hook())), \
             patch.object(P, 'preflight', side_effect=P.Refuse('runtime appeared')) as check:
            with self.assertRaises(P.Refuse): P.main()
            check.assert_called_once()
        with patch('sys.argv', ['helper', 'hook', *PINS]), patch('sys.stdin', io.StringIO(hook().replace(' - < ', ' 1 < '))), \
             patch.object(P, 'preflight') as check:
            with self.assertRaises(P.Refuse): P.main()
            check.assert_not_called()

    def test_guard_failure_exits_even_when_caller_disables_errexit(self):
        import tempfile
        import re
        with tempfile.TemporaryDirectory() as temporary:
            helper = Path(temporary)/'worker-docker-plan.py'
            helper.write_text("import sys\nif sys.argv[1]=='preflight': print('{}')\nelse: sys.exit(2)\n")
            function = re.search(r'^install_apt_worker_fresh\(\) \{\n.*?^\}',
                                 (ROOT/'scripts/ensure-docker.sh').read_text(), re.M|re.S).group()
            body = ('set +e\nSCRIPT_DIR='+__import__('shlex').quote(temporary)+'\n'
                    'die() { exit "$1"; }\n'
                    'mkdir() { echo MUTATION; return 95; }; mktemp() { echo MUTATION; return 95; }\n'
                    'curl() { echo MUTATION; return 95; }; apt-get() { echo MUTATION; return 95; }\n'+
                    function+'\ninstall_apt_worker_fresh || printf UNSAFE_CONTINUATION\n')
            result = subprocess.run(['bash','-c',body],text=True,capture_output=True,timeout=5)
            self.assertEqual(result.returncode,2,result.stdout+result.stderr)
            self.assertNotIn('MUTATION',result.stdout)
            self.assertNotIn('UNSAFE_CONTINUATION',result.stdout)

    def test_worker_route_is_explicit_and_legacy_install_unchanged(self):
        script = (ROOT/'scripts/ensure-docker.sh').read_text()
        def function(text, name):
            return __import__('re').search(r'^'+name+r'\(\) \{\n.*?^\}', text, __import__('re').M|__import__('re').S).group()
        self.assertEqual(__import__('hashlib').sha256(function(script, 'install_apt').encode()).hexdigest(),
                         'bacdcd9dd19aa510a3507f8a011fdc86fd9f8802073118215d6fcc086c21aac6')
        fresh = function(script, 'install_apt_worker_fresh')
        self.assertLess(fresh.index('preflight'), fresh.index('mkdir'))
        self.assertLess(fresh.index('simulation "'), fresh.index('DPkg::Pre-Install-Pkgs'))
        self.assertIn('Version=2', fresh)
        self.assertIn('NEEDRESTART_MODE=l', fresh)
        self.assertNotIn('retry 3 4', fresh)  # partial package apply is not blindly repeated
        bootstrap = (ROOT/'scripts/bootstrap.sh').read_text()
        self.assertIn('[ "$BS_WORKER" != 1 ] || docker_args+=(--worker-fresh-install)', bootstrap)


if __name__ == '__main__':
    unittest.main()
