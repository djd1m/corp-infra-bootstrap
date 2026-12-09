#!/usr/bin/python3 -I
"""Fail-closed fresh-worker Docker package boundary; never a general apt repair."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

PACKAGES = ('docker-ce', 'docker-ce-cli', 'containerd.io',
            'docker-buildx-plugin', 'docker-compose-plugin')
PREREQUISITES = ('ca-certificates', 'curl', 'gnupg')
CONFLICTS = ('docker.io', 'docker-compose', 'docker-compose-v2', 'podman-docker', 'containerd', 'runc')
ENV = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'HOME': '/root', 'LANG': 'C', 'LC_ALL': 'C'}
VERSION = re.compile(r'[A-Za-z0-9.+:~_-]{1,200}\Z')
FINGERPRINT = '9DC858229FC7DD38854AE2D88D81803C0EBFCD88'


class Refuse(ValueError):
    pass


def run(argv):
    result = subprocess.run(argv, capture_output=True, text=True, env=ENV, timeout=30)
    if result.returncode:
        raise Refuse('read-only package command failed')
    return result.stdout


def installed(text):
    values = {}
    for line in text.splitlines():
        parts = line.split('\t')
        if len(parts) != 3 or parts[0] in values:
            raise Refuse('unsupported dpkg inventory')
        if parts[1] != 'un ':
            values[parts[0]] = (parts[1], parts[2])
    return values


def current():
    return installed(run(['/usr/bin/dpkg-query', '-W', '-f=${binary:Package}\t${db:Status-Abbrev}\t${Version}\n']))


def trusted_directory(path):
    if not path.is_absolute() or '..' in path.parts:
        raise Refuse('canonical absolute directory required')
    for part in (path, *path.parents):
        info = part.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise Refuse('root-owned non-writable directory required')


def trusted_file(path):
    trusted_directory(path.parent)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_nlink != 1 or info.st_mode & 0o022:
        raise Refuse('trusted regular file required')


def preflight(values=None):
    values = current() if values is None else values
    for package in PREREQUISITES:
        if values.get(package, ('', ''))[0] != 'ii ':
            raise Refuse('prerequisite must already be fully installed: ' + package)
    for package in PACKAGES + CONFLICTS:
        if any(name.split(':')[0] == package and row[0] != 'un ' for name, row in values.items()):
            raise Refuse('existing or residual Docker/container runtime package requires separate review')
    if run(['/usr/bin/dpkg', '--audit']).strip():
        raise Refuse('pending dpkg configuration requires separate review')
    for path in (Path('/var/lib/docker'), Path('/var/lib/containerd')):
        if os.path.lexists(path):
            trusted_directory(path)
            if any(path.iterdir()):
                raise Refuse('existing container data requires separate review')
    for path in (Path('/etc/docker/daemon.json'), Path('/usr/bin/docker'),
                 Path('/usr/local/bin/docker'), Path('/usr/bin/containerd')):
        if os.path.lexists(path):
            raise Refuse('existing Docker configuration or binary requires separate review')
    trusted_file(Path(__file__).absolute())
    if not re.fullmatch(r'/[A-Za-z0-9_./-]+', str(Path(__file__).absolute())):
        raise Refuse('unsupported hook command path')
    return values


def pins(arguments):
    result = {}
    for item in arguments:
        name, sep, version = item.partition('=')
        if not sep or name not in PACKAGES or name in result or not VERSION.fullmatch(version):
            raise Refuse('exact unique Docker package versions required')
        result[name] = version
    if set(result) != set(PACKAGES):
        raise Refuse('exact five Docker packages required')
    return result


def candidates():
    result = []
    for name in PACKAGES:
        rows = re.findall(r'^  Candidate: (\S+)$', run(['/usr/bin/apt-cache', 'policy', name]), re.M)
        if len(rows) != 1 or rows[0] == '(none)' or not VERSION.fullmatch(rows[0]):
            raise Refuse('Docker candidate version unavailable')
        result.append(name + '=' + rows[0])
    return result


def simulation(text, expected):
    unpacked, configured = {}, set()
    summary = []
    for line in text.splitlines():
        if line.startswith('Inst '):
            match = re.fullmatch(r'Inst ([a-z0-9.+-]+) \((\S+)(?: .*)?\)', line)
            if not match or match[1] not in expected or match[1] in unpacked or match[2] != expected[match[1]]:
                raise Refuse('simulation would change existing or unreviewed packages')
            unpacked[match[1]] = match[2]
        elif line.startswith('Conf '):
            match = re.fullmatch(r'Conf ([a-z0-9.+-]+) \((\S+)(?: .*)?\)', line)
            if not match or match[1] not in expected or match[1] in configured or match[2] != expected[match[1]]:
                raise Refuse('simulation includes unsupported configuration')
            configured.add(match[1])
        elif line.startswith(('Remv ', 'Purg ')):
            raise Refuse('simulation includes package removal')
        elif ' upgraded,' in line:
            summary.append(re.fullmatch(r'0 upgraded, 5 newly installed, 0 to remove and [0-9]+ not upgraded\.', line))
    if set(unpacked) != set(expected) or configured != set(expected) or len(summary) != 1 or summary[0] is None:
        raise Refuse('simulation does not prove exact fresh five-package transaction')


def hook(text, expected):
    """APT documented protocol2: validate FINAL transaction before invoking dpkg."""
    lines = text.splitlines()
    if not lines or lines.pop(0) != 'VERSION 2' or '' not in lines:
        raise Refuse('APT hook protocol2 required')
    lines = lines[lines.index('') + 1:]
    unpacked, configured = set(), set()
    for line in lines:
        fields = line.split()
        if len(fields) != 5:
            raise Refuse('unsupported APT transaction action')
        name, old, direction, new, action = fields
        if name not in expected or old != '-' or direction != '<' or new != expected[name]:
            raise Refuse('APT final transaction would change existing or unreviewed packages')
        if action == '**CONFIGURE**':
            if name in configured:
                raise Refuse('duplicate APT configure action')
            configured.add(name)
        else:
            if name in unpacked or not action.startswith('/') or not action.endswith('.deb') or '**' in action:
                raise Refuse('unsupported APT unpack action')
            unpacked.add(name)
    if unpacked != set(expected) or configured != set(expected):
        raise Refuse('APT final transaction does not match exact five-package plan')


def key_fingerprint(text):
    primary, pending = [], False
    for line in text.splitlines():
        fields = line.split(':')
        if fields[0] == 'pub':
            pending = True
        elif fields[0] == 'fpr' and pending:
            if len(fields) < 10:
                raise Refuse('unsupported key fingerprint output')
            primary.append(fields[9]); pending = False
    if primary != [FINGERPRINT]:
        raise Refuse('Docker repository key fingerprint differs')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['preflight', 'candidates', 'simulation', 'hook', 'verify', 'key', 'directory', 'file'])
    parser.add_argument('arguments', nargs='*')
    args = parser.parse_args()
    if args.mode in ('simulation', 'hook', 'key'):
        data = sys.stdin.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            raise Refuse('bounded package evidence required')
        if args.mode == 'key':
            key_fingerprint(data)
        else:
            expected = pins(args.arguments)
            (simulation if args.mode == 'simulation' else hook)(data, expected)
            if args.mode == 'hook':
                # Revalidate absence immediately before any dpkg package action.
                preflight()
    elif args.mode == 'preflight':
        print(json.dumps(preflight(), sort_keys=True))
    elif args.mode == 'candidates':
        print('\n'.join(candidates()))
    elif args.mode in ('directory', 'file'):
        if len(args.arguments) != 1:
            raise Refuse('one path required')
        (trusted_directory if args.mode == 'directory' else trusted_file)(Path(args.arguments[0]))
    else:
        expected = pins(args.arguments)
        before = json.load(sys.stdin)
        after = current()
        if any(after.get(name) != tuple(row) for name, row in before.items()):
            raise Refuse('previous package inventory changed; inspect, do not repeat')
        added = set(after) - set(before)
        if added != set(expected) or any(after.get(name) != ('ii ', version) for name, version in expected.items()):
            raise Refuse('installed package inventory differs from exact plan')
        if run(['/usr/bin/dpkg', '--audit']).strip():
            raise Refuse('dpkg configuration incomplete')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError):
        print('REFUSED: fresh-worker Docker package boundary failed; inspect retained apt evidence', file=sys.stderr)
        raise SystemExit(2)
