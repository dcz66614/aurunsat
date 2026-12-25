"""Frozen-snapshot access for the census: source URLs/hashes plus
thin wrappers over aur_unsat.universe (the shared loader also used by
the CLI, so census and CLI universes cannot drift)."""
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
sys.path.insert(0, os.path.join(ROOT, 'src'))

from aur_unsat.universe import (  # noqa: E402,F401
    TESTING_REPOS, build_providers, load_aur as _load_aur,
    load_official as _load_official, parse_desc as _parse_desc)

_MIRROR = 'https://geo.mirror.pkgbuild.com'
SOURCES = {
    'aur-meta-ext.json.gz':
        'https://aur.archlinux.org/packages-meta-ext-v1.json.gz',
    'core.db.tar.gz': f'{_MIRROR}/core/os/x86_64/core.db.tar.gz',
    'extra.db.tar.gz': f'{_MIRROR}/extra/os/x86_64/extra.db.tar.gz',
    'multilib.db.tar.gz':
        f'{_MIRROR}/multilib/os/x86_64/multilib.db.tar.gz',
    'core-testing.db.tar.gz':
        f'{_MIRROR}/core-testing/os/x86_64/core-testing.db.tar.gz',
    'extra-testing.db.tar.gz':
        f'{_MIRROR}/extra-testing/os/x86_64/extra-testing.db.tar.gz',
    'multilib-testing.db.tar.gz':
        f'{_MIRROR}/multilib-testing/os/x86_64/multilib-testing.db.tar.gz',
}


def snapshot_hashes():
    out = {}
    for fn, url in SOURCES.items():
        path = os.path.join(DATA, fn)
        if not os.path.exists(path):
            continue
        h = hashlib.sha256()
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(1 << 20), b''):
                h.update(chunk)
        out[fn] = {'url': url, 'bytes': os.path.getsize(path),
                   'sha256': h.hexdigest()}
    return out


def load_aur():
    return _load_aur(DATA)


def load_official():
    return _load_official(DATA)


def load_testing():
    return _load_official(DATA, repos=TESTING_REPOS)
