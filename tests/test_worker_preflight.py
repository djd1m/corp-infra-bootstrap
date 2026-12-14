"""Read-only selection, strict readiness and safe resume."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import jsonschema
from test_worker_profile import ROOT, bootstrap_functions


class WorkerPreflight(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {**os.environ, "CI_ROOT": str(self.root / "repos"),
                    "CI_STATE": str(self.root), "CI_PROFILE_DIR": str(ROOT / "profiles"),
                    "CI_PROVIDER_DIR": str(ROOT / "providers"), "CI_LOGDIR": str(self.root / "logs")}

    def candidate(self, memory, recorded=None):
        if recorded:
            (self.root / "state.json").write_text(json.dumps({"profile": recorded}))
        # Real parsing and sizing over deterministic host facts.
        body = (ROOT / "scripts/recon.sh").read_text().rsplit('main "$@"', 1)[0]
        harness = body + """
cpu_count() { echo 12; }
ram_total_mb() { echo "$MEM"; }
disk_total_gb() { echo 400; }
disk_free_gb() { echo 350; }
df() { :; }
ip() {
    if [ "$*" = "-j -d link show up" ]; then
        echo '[{"ifname":"tailscale0","linkinfo":{"info_kind":"tun"}},{"ifname":"br0","linkinfo":{"info_kind":"bridge"}}]'
    else return 1; fi
}
docker() { [ "${!#}" = "${PRESENT:-none}" ]; }
detect_os() { OS_ID=ubuntu; OS_ID_LIKE=debian; OS_KERNEL=6.8; OS_ARCH=x86_64; OS_VERSION_ID=24.04; OS_PRETTY=Ubuntu; OS_TIER=supported; }
main --worker-candidate
"""
        script = self.root / "scripts/recon.sh"
        script.parent.mkdir(exist_ok=True)
        (self.root / "lib").symlink_to(ROOT / "lib")
        script.write_text(harness)
        result = subprocess.run(["bash", str(script)], env=dict(self.env, MEM=str(memory)),
                                text=True, capture_output=True)
        self.assertTrue(result.stdout, result.stderr)
        data = json.loads(result.stdout)
        jsonschema.validate(data, json.loads((ROOT / "schemas/recon.schema.json").read_text()))
        self.assertEqual(data["judgments"]["exit_code"], result.returncode)
        self.assertEqual(data["facts"]["network"]["vpn_candidates"], ["tailscale0"])
        self.assertFalse((self.root / "recon").exists())
        self.assertFalse((self.root / "logs").exists())
        return result.returncode, data["judgments"]["profile_recommended"]

    def test_stopped_server_conflicts(self):
        self.env["PRESENT"] = "corp-gitlab"
        self.assertEqual(self.candidate(35000), (1, ""))

    def test_suggest_small(self):
        self.assertEqual(self.candidate(16000), (0, "ordinary-worker-small-v1"))

    def test_prefer_full(self):
        self.assertEqual(self.candidate(35000), (0, "ordinary-worker-v1"))

    def test_preserve_existing(self):
        self.assertEqual(self.candidate(35000, "ordinary-worker-small-v1"), (0, "ordinary-worker-small-v1"))

    def test_no_downgrade(self):
        self.assertEqual(self.candidate(16000, "ordinary-worker-v1"), (2, ""))

    def test_insufficient(self):
        self.assertEqual(self.candidate(8000), (2, ""))

    def test_strict_readiness(self):
        for command, rc, first in [
            ('state_check() { return 0; }; stage_check_cmd() { echo /bin/true; }', 0, ""),
            ('state_check() { return 0; }; stage_check_cmd() { echo /bin/false; }', 1, "security"),
            ('state_check() { return 2; }; stage_check_cmd() { echo /missing; }', 2, "security"),
            ('state_check() { return 2; }; stage_check_cmd() { echo /bin/false; }', 1, "security"),
        ]:
            result = bootstrap_functions(command + '\nBS_REQUIRE_READY=1; run_check', self.env)
            self.assertEqual(result.returncode, rc, result.stdout + result.stderr)
            if first:
                self.assertIn("--from " + first, result.stdout)

    def test_resume_rejects_bad_options_before_writes(self):
        for flags in (["--from", "typo"], ["--stage", "backup", "--from", "backup"], ["--require-ready"]):
            result = subprocess.run([str(ROOT / "scripts/bootstrap.sh"), *flags], env=self.env,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(list(self.root.iterdir()), [])
