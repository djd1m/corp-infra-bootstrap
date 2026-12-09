"""Versioned opt-in node plan; legacy and new modes cannot silently mix."""
import hashlib
from pathlib import Path
import unittest

import test_node_config as support
MODULE, ROOT, public_recipient = support.MODULE, support.ROOT, support.public_recipient


class ProdEscrowNodeConfig(unittest.TestCase):
    options = support.NodeConfig.options
    prepare = support.NodeConfig.prepare
    write_plan = support.NodeConfig.write_plan
    resolve = support.NodeConfig.resolve

    def setUp(self):
        support.NodeConfig.setUp(self)
        self.value = {'schema_version': 2, 'node_id': 'fixture-worker',
            'machine_id': 'a' * 32, 'profile': 'ordinary-worker-small-v1',
            'secrets_policy_mode': 'prod-escrow-no-ci-v1',
            'recipients': {'prod': public_recipient(3)}}
        self.write_plan()
        self.template.write_bytes((ROOT / 'tests/fixtures/node-config/prod-escrow-no-ci-v1.yaml').read_bytes())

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


if __name__ == '__main__':
    unittest.main()
