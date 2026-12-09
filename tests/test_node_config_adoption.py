"""Explicit public-only adoption: real age binding and no hidden legacy data."""
import builtins
import io
import os
from pathlib import Path
import subprocess
import unittest
from unittest import mock

import test_node_config as support

MODULE = support.MODULE


@unittest.skipUnless(Path('/usr/bin/age-keygen').is_file(), 'real age-keygen required')
class ExistingProdPolicyAdoption(unittest.TestCase):
    options = support.NodeConfig.options
    write_plan = support.NodeConfig.write_plan

    def setUp(self):
        support.NodeConfig.setUp(self)
        self.legacy_root = self.base / 'legacy'
        self.legacy_root.mkdir(mode=0o700)
        self.key = self.base / 'existing-identity.txt'
        subprocess.run(['/usr/bin/age-keygen', '-o', str(self.key)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.public = subprocess.check_output(
            ['/usr/bin/age-keygen', '-y', str(self.key)], text=True).strip()
        self.value = {'schema_version': 2, 'node_id': 'fixture-worker',
                      'machine_id': 'a' * 32, 'profile': 'ordinary-worker-small-v1',
                      'secrets_policy_mode': 'prod-escrow-no-ci-v1',
                      'recipients': {'prod': self.public}}
        self.write_plan()
        self.template.write_bytes((support.ROOT /
            'tests/fixtures/node-config/prod-escrow-no-ci-v1.yaml').read_bytes())
        self.policy = self.legacy_root / 'security/.sops.yaml'
        self.policy.parent.mkdir(mode=0o700)
        self.policy.write_text(self.template.read_text().replace('<prod-recipient>', self.public))
        self.policy.chmod(0o600)

    def prepare(self, check=False, adopt=True):
        MODULE.prepare(self.plan, self.template, check, **self.options(),
                       legacy_root=self.legacy_root, adopt_existing=adopt, key=self.key)

    def test_default_refuses_selected_policy_and_explicit_check_writes_nothing(self):
        before = {str(p): p.lstat().st_mtime_ns for p in self.base.rglob('*')}
        with self.assertRaises(MODULE.Invalid):
            self.prepare(check=True, adopt=False)
        self.prepare(check=True)
        self.assertFalse(self.root.exists())
        self.assertEqual(before, {str(p): p.lstat().st_mtime_ns for p in self.base.rglob('*')})

    def test_real_adoption_preserves_policy_and_key_metadata_repeat_is_noop(self):
        old_policy = self.policy.read_bytes()
        key_before = self.key.stat()
        self.prepare()
        self.assertEqual((self.root / 'security/.sops.yaml').read_bytes(), old_policy)
        self.assertEqual(self.policy.read_bytes(), old_policy)
        key_after = self.key.stat()
        for field in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns'):
            self.assertEqual(getattr(key_before, field), getattr(key_after, field))
        self.assertEqual(MODULE.validate_layout(**self.options())['node_id'], 'fixture-worker')
        before = {str(p): (p.read_bytes(), p.stat().st_mtime_ns)
                  for p in self.root.rglob('*') if p.is_file()}
        self.prepare()
        self.assertEqual(before, {str(p): (p.read_bytes(), p.stat().st_mtime_ns)
                         for p in self.root.rglob('*') if p.is_file()})

    def test_mismatched_real_identity_refused_even_on_repeat(self):
        self.prepare()
        self.key.unlink()
        subprocess.run(['/usr/bin/age-keygen', '-o', str(self.key)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with self.assertRaises(MODULE.Invalid):
            self.prepare()

    def test_no_private_file_is_opened_by_python(self):
        def guarded(original):
            def open_file(path, *args, **kwargs):
                if not isinstance(path, int):
                    self.assertNotEqual(Path(path), self.key)
                return original(path, *args, **kwargs)
            return open_file
        with mock.patch.object(MODULE.os, 'open', side_effect=guarded(MODULE.os.open)), \
                mock.patch.object(builtins, 'open', side_effect=guarded(builtins.open)), \
                mock.patch.object(io, 'open', side_effect=guarded(io.open)):
            self.prepare()

    def test_identity_change_before_publication_refuses_without_external_layout(self):
        real = MODULE.existing_identity_recipient
        calls = 0
        def changed_before_second_check(*args):
            nonlocal calls
            calls += 1
            if calls == 2:
                self.key.unlink()
                subprocess.run(['/usr/bin/age-keygen', '-o', str(self.key)], check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return real(*args)
        with mock.patch.object(MODULE, 'existing_identity_recipient',
                               side_effect=changed_before_second_check):
            with self.assertRaises(MODULE.Invalid):
                self.prepare()
        self.assertEqual(calls, 2)
        self.assertFalse(self.root.exists())
        self.assertFalse(list(self.root.parent.glob('.node-config-*')))

    def test_missing_bad_permissions_or_symlink_identity_refused(self):
        self.key.chmod(0o644)
        with self.assertRaises(MODULE.Invalid):
            self.prepare()
        self.key.chmod(0o600)
        real_key = self.key.with_suffix('.saved')
        self.key.rename(real_key)
        self.key.symlink_to(real_key)
        with self.assertRaises(MODULE.Invalid):
            self.prepare()
        self.key.unlink()
        with self.assertRaises(FileNotFoundError):
            self.prepare()
        self.assertFalse(self.root.exists())

    def test_wrong_recipient_policy_extra_role_and_missing_policy_refused(self):
        original = self.policy.read_text()
        cases = (original.replace(self.public, support.public_recipient(4)),
                 original + '# corp-infra-recipient: ci ' + support.public_recipient(1) + '\n',
                 original.replace('secrets/', 'public/'))
        for text in cases:
            self.policy.write_text(text)
            with self.assertRaises(MODULE.Invalid):
                self.prepare()
            self.assertFalse(self.root.exists())
        self.policy.unlink()
        with self.assertRaises(MODULE.Invalid):
            self.prepare()

    def test_ciphertext_and_unknown_secret_data_are_not_hidden(self):
        folder = self.legacy_root / 'backup/secrets'
        folder.mkdir(parents=True, mode=0o700)
        folder.parent.chmod(0o700)
        for name in ('previous.enc.env', 'credentials.env', 'README.md', '.gitkeep'):
            path = folder / name
            path.write_bytes(b'opaque existing data')
            path.chmod(0o600)
            with self.assertRaises(MODULE.Invalid):
                self.prepare()
            path.unlink()
            self.assertFalse(self.root.exists())
        (folder / '.gitkeep').touch(mode=0o600)
        self.prepare()

    def test_only_exact_pinned_security_public_document_is_allowed(self):
        folder = self.legacy_root / 'security/secrets'
        folder.mkdir(mode=0o700)
        document = folder / 'README.md'
        document.write_bytes((support.ROOT /
            'tests/fixtures/node-config/security-secrets-readme.txt').read_bytes())
        document.chmod(0o644)
        self.prepare(check=True)
        self.assertFalse(self.root.exists())
        document.write_bytes(document.read_bytes() + b'\nlocal content\n')
        with self.assertRaises(MODULE.Invalid):
            self.prepare()
        self.assertFalse(self.root.exists())

    def test_links_special_files_and_scan_errors_refuse(self):
        link = self.legacy_root / 'security/unknown'
        link.symlink_to(self.base)
        with self.assertRaises(MODULE.Invalid):
            self.prepare()
        link.unlink()
        os.mkfifo(link)
        with self.assertRaises(MODULE.Invalid):
            self.prepare()
        link.unlink()
        def failed_walk(*args, **kwargs):
            kwargs['onerror'](PermissionError('synthetic denied inventory'))
            return iter(())
        with mock.patch.object(MODULE.os, 'walk', side_effect=failed_walk):
            with self.assertRaises(PermissionError):
                self.prepare()
        self.assertFalse(self.root.exists())

    def test_legacy_plan_cannot_silently_opt_in(self):
        self.value = {'schema_version': 1, 'node_id': 'fixture-worker',
                      'machine_id': 'a' * 32, 'profile': 'ordinary-worker-small-v1',
                      'recipients': {'ci': support.public_recipient(1),
                                     'break_glass': support.public_recipient(2)}}
        self.write_plan()
        with self.assertRaises(MODULE.Invalid):
            self.prepare()


if __name__ == '__main__':
    unittest.main()
