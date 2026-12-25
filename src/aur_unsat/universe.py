"""Shared provider-universe loading for the CLI and the census
analysis (single implementation, so the two cannot drift).

A snapshot directory holds aur-meta-ext.json.gz plus official repo
databases <repo>.db.tar.gz.  The universe maps each provided name to
(provider_package, provided_version_or_None, source) entries: every
official and AUR package provides its own name at its version plus its
Provides entries (only 'name' / 'name=version' are legal provides),
and official package groups are unversioned providers.
"""
import gzip
import json
import os
import tarfile

from aur_unsat.core import parse_provide

OFFICIAL_REPOS = ('core', 'extra', 'multilib')
TESTING_REPOS = ('core-testing', 'extra-testing', 'multilib-testing')


def parse_desc(text):
    fields, key = {}, None
    for line in text.splitlines():
        if line.startswith('%') and line.endswith('%') and len(line) > 2:
            key = line[1:-1]
            fields[key] = []
        elif line.strip() and key:
            fields[key].append(line.strip())
    return fields


def load_aur(data_dir):
    with gzip.open(os.path.join(data_dir, 'aur-meta-ext.json.gz'),
                   'rt') as f:
        return json.load(f)


def load_official(data_dir, repos=OFFICIAL_REPOS):
    """Returns list of {name, version, provides, groups, repo}."""
    pkgs = []
    for repo in repos:
        path = os.path.join(data_dir, f'{repo}.db.tar.gz')
        if not os.path.exists(path):
            continue
        with tarfile.open(path) as tf:
            for member in tf.getmembers():
                if not member.name.endswith('/desc'):
                    continue
                f = parse_desc(tf.extractfile(member).read().decode(
                    'utf-8', 'replace'))
                if 'NAME' in f and 'VERSION' in f:
                    pkgs.append({
                        'name': f['NAME'][0], 'version': f['VERSION'][0],
                        'provides': f.get('PROVIDES', []),
                        'groups': f.get('GROUPS', []), 'repo': repo,
                    })
    return pkgs


def build_providers(aur, official, include_aur=True, include_groups=True):
    providers = {}

    def add(name, pkg, version, source):
        providers.setdefault(name, []).append((pkg, version, source))

    for p in official:
        add(p['name'], p['name'], p['version'], 'official')
        for rel in p['provides']:
            parsed = parse_provide(rel)
            if parsed:
                add(parsed[0], p['name'], parsed[1], 'official')
        if include_groups:
            for g in p['groups']:
                add(g, f'group:{g}', None, 'group')
    if include_aur:
        for p in aur:
            add(p['Name'], p['Name'], p['Version'], 'aur')
            for rel in p.get('Provides') or []:
                parsed = parse_provide(rel)
                if parsed:
                    add(parsed[0], p['Name'], parsed[1], 'aur')
    return providers


def load_universe(data_dir):
    """(aur_packages, providers) from a snapshot directory."""
    aur = load_aur(data_dir)
    official = load_official(data_dir)
    return aur, build_providers(aur, official)
