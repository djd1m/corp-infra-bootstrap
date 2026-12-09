"""Versioned opt-in node plan; legacy and new modes cannot silently mix."""
import hashlib
from pathlib import Path
import unittest
from unittest import mock

import test_node_config as support
MODULE, ROOT, public_recipient = support.MODULE, support.ROOT, support.public_recipient


class ProdEscrowNodeConfig(unittest.TestCase):
    options = support.NodeConfig.options
    write_plan = support.NodeConfig.write_plan
    resolve = support.NodeConfig.resolve

    def setUp(self):
        support.NodeConfig.setUp(self)
        self.legacy_root = self.base / 'legacy'
        self.legacy_root.mkdir(mode=0o700)
        self.value = {'schema_version': 2, 'node_id': 'fixture-worker',
            'machine_id': 'a' * 32, 'profile': 'ordinary-worker-small-v1',
            'secrets_policy_mode': 'prod-escrow-no-ci-v1',
            'recipients': {'prod': public_recipient(3)}}
        self.write_plan()
        self.template.write_bytes((ROOT / 'tests/fixtures/node-config/prod-escrow-no-ci-v1.yaml').read_bytes())

    def prepare(self, check=False):
        MODULE.prepare(self.plan, self.template, check, **self.options(), legacy_root=self.legacy_root)

    # This class reuses setup/helpers only; the legacy assertions stay in the
    # original NodeConfig suite and must continue to pass unchanged.
    def test_optin_prepare_readonly_then_real_and_idempotent(self):
        self.prepare(check=True)
        self.assertFalse(self.root.exists())
        self.prepare()
        policy = self.root / 'security/.sops.yaml'
        self.assertEqual(MODULE.policy_roles(policy.read_text()), {'prod': self.value['recipients']['prod']})
        self.assertEqual(self.resolve('secrets'), str(self.root / 'pop-agents/secrets'))
        before = {str(p): (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.rglob('*') if p.is_file()}
        self.prepare()
        self.assertEqual(before, {str(p): (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.rglob('*') if p.is_file()})

    def test_optin_plan_rejects_missing_flag_wrong_version_roles_and_key(self):
        original = dict(self.value)
        cases = [dict(original, schema_version=1), dict(original, schema_version=True),
                 {k: v for k, v in original.items() if k != 'secrets_policy_mode'},
                 dict(original, secrets_policy_mode='unknown'),
                 dict(original, secrets_policy_mode=None),
                 dict(original, recipients={'prod': 'age1invalid'}),
                 dict(original, recipients={'prod': '<prod-recipient>'}),
                 dict(original, recipients={'prod': public_recipient(3), 'ci': public_recipient(1)})]
        for candidate in cases:
            self.value = candidate
            self.write_plan()
            with self.assertRaises(MODULE.Invalid):
                self.prepare(check=True)
            self.assertFalse(self.root.exists())

    def test_legacy_plan_with_null_mode_is_not_implicit_default(self):
        self.value = {'schema_version': 1, 'node_id': 'fixture-worker',
            'machine_id': 'a' * 32, 'profile': 'ordinary-worker-small-v1',
            'recipients': {'ci': public_recipient(1), 'break_glass': public_recipient(2)},
            'secrets_policy_mode': None}
        self.write_plan()
        self.template.write_bytes((ROOT / 'tests/fixtures/node-config/public-policy.yaml').read_bytes())
        with self.assertRaises(MODULE.Invalid):
            self.prepare(check=True)

    def test_canonical_mode_drift_and_tampering_refused(self):
        self.prepare()
        policy = self.root / 'security/.sops.yaml'
        original = policy.read_text()
        for candidate in (original + '# corp-infra-policy-mode: prod-escrow-no-ci-v1\n',
                original.replace('prod-escrow-no-ci-v1', 'unknown'),
                original.replace('secrets/', 'public/'),
                original + '# corp-infra-recipient: ci ' + public_recipient(1) + '\n'):
            policy.write_text(candidate)
            with self.assertRaises(MODULE.Invalid):
                self.resolve()
        policy.write_text(original)
        self.value['recipients']['prod'] = public_recipient(4)
        self.write_plan()
        with self.assertRaises(MODULE.Invalid):
            self.prepare()

    def test_existing_legacy_ciphertext_cannot_be_hidden_by_new_external_root(self):
        path = self.legacy_root / 'security/secrets/previous.enc.yaml'
        path.parent.mkdir(parents=True, mode=0o700)
        path.parent.parent.chmod(0o700)
        path.write_text('opaque ciphertext')
        path.chmod(0o600)
        for check in (True, False):
            with self.assertRaises(MODULE.Invalid):
                self.prepare(check=check)
            self.assertFalse(self.root.exists())
        self.assertEqual(self.resolve('secrets/previous.enc.yaml', 'security'),
                         '/opt/legacy/secrets/previous.enc.yaml')

    def test_legacy_links_and_unreadable_inventory_refuse_preparation(self):
        path = self.legacy_root / 'backup/secrets'
        path.parent.mkdir(parents=True, mode=0o700)
        path.symlink_to(self.base)
        with self.assertRaises(MODULE.Invalid):
            self.prepare()
        path.unlink()
        def walk_error(*args, **kwargs):
            kwargs['onerror'](PermissionError('synthetic scan failure'))
            return iter(())
        with mock.patch.object(MODULE.os, 'walk', side_effect=walk_error):
            with self.assertRaises(PermissionError):
                self.prepare()
        self.assertFalse(self.root.exists())

    def test_pristine_legacy_policy_allowed_but_assigned_roles_and_drift_refused(self):
        policy = self.legacy_root / 'security/.sops.yaml'
        policy.parent.mkdir(parents=True, mode=0o700)
        original = (ROOT / 'tests/fixtures/node-config/public-policy.yaml').read_text()
        for prod in ('<prod-recipient>', self.value['recipients']['prod']):
            policy.write_text(original.replace('<prod-recipient>', prod))
            policy.chmod(0o600)
            self.prepare(check=True)
        for text in (original.replace('<ci-recipient>', public_recipient(1)),
                     original + '\n# corp-infra-recipient: ci ' + public_recipient(1) + '\n',
                     original.replace('secrets/', 'public/'),
                     original.replace('<prod-recipient>', public_recipient(4))):
            policy.write_text(text)
            with self.assertRaises(MODULE.Invalid):
                self.prepare()
            self.assertFalse(self.root.exists())


if __name__ == '__main__':
    unittest.main()
