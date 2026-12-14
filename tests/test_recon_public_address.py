"""A complete local address inventory must survive pipefail and producer failure."""
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PublicAddressInventory(unittest.TestCase):
    def run_inventory(self, public, exit_code=0):
        source = (ROOT / 'scripts/recon.sh').read_text()
        block = source.split('    F_PUBLIC_IPV4_KNOWN=0\n', 1)[1].split('    # listening sockets', 1)[0]
        producer = '''
ip() {
    python3 -c 'import sys; sys.stdout.write(("2: eth0 inet ADDRESS/32 scope global eth0\\n" * 50000))'
    return EXIT_CODE
}
F_PUBLIC_IPV4_KNOWN=0
'''.replace('ADDRESS', '198.51.100.7' if public else '10.0.0.7').replace('EXIT_CODE', str(exit_code))
        result = subprocess.run(['bash', '--noprofile', '--norc', '-c',
                                 'set -Eeuo pipefail\n' + producer + block +
                                 '\nprintf "%s" "$F_PUBLIC_IPV4_KNOWN"\n'],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        return result.stdout

    def test_large_public_inventory_is_not_lost_to_sigpipe(self):
        self.assertEqual(self.run_inventory(True), '1')

    def test_private_only_or_failed_producer_never_claims_public_address(self):
        self.assertEqual(self.run_inventory(False), '0')
        self.assertEqual(self.run_inventory(True, 2), '0')


if __name__ == '__main__':
    unittest.main()
