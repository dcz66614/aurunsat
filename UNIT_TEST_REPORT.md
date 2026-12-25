# Unit test report — AurUnsat (R2)

## pytest output
```
................                                                         [100%]
16 passed in 0.09s
```

## verify_all output
```
ALL PASS
```

## CLI live check (frozen snapshot)
```
$ aur-unsat r-tadar --data-dir data --no-fetch
r-tadar 1.12.0-1: strict
  unsatisfied (Depends): r-seqinfo [unsatisfied_missing]
exit 1
$ aur-unsat yay --data-dir data --no-fetch
yay 13.1.1-1: resolved
exit 0
```

## tests/test_core.py
```python
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))

from aur_unsat.core import (check_relation, classify_package,  # noqa: E402
                            parse_provide, parse_relation, vercmp)


def test_vercmp_epoch_dominates():
    assert vercmp('1:1.0', '2.0') == 1
    assert vercmp('2.0', '1:1.0') == -1
    # epoch only when string starts with digits + ':'; a non-numeric
    # prefix is not an epoch and must not zero the other side
    assert vercmp('x:1.0', '1:1.0') == -1
    assert vercmp('2:1.0', '10:0.1') == -1


def test_vercmp_pkgrel_only_if_both():
    assert vercmp('1.0-1', '1.0-2') == -1
    assert vercmp('1.0', '1.0-1') == 0
    assert vercmp('1.0-1', '1.0') == 0


def test_vercmp_numeric_segments():
    assert vercmp('1.10', '1.9') == 1
    assert vercmp('1.0', '1.0.1') == -1
    assert vercmp('2025.11.24.00', '2026.11.23.00-1') == -1
    assert vercmp('1.01', '1.1') == 0


def test_vercmp_libalpm_separator_semantics():
    # separator-led trailing segment sorts AFTER no segment
    assert vercmp('1.0.r12.gabc', '1.0') == 1
    assert vercmp('1.0.a', '1.0') == 1
    assert vercmp('1.0+git1', '1.0') == 1
    assert vercmp('1.0_p1', '1.0') == 1
    # '~' is an ordinary separator in libalpm, NOT Debian pre-release
    assert vercmp('1.0~rc1', '1.0') == 1
    # bare trailing alpha sorts BEFORE no segment
    assert vercmp('1.0a', '1.0') == -1
    assert vercmp('4.0.0a2', '4.0.0') == -1
    assert vercmp('1.0beta', '1.0') == -1
    assert vercmp('1.0a', '1.0b') == -1
    # separator count matters when both segments have bodies
    assert vercmp('1.1', '1_1') == 0
    assert vercmp('1.1', '1..1') == -1
    assert vercmp('1rev', '1.rev') == -1
    assert vercmp('1', '.1') == -1
    # dangling separators
    assert vercmp('1', '1.') == -1
    assert vercmp('1.', '1.0') == -1
    assert vercmp('1..a', '1.') == -1
    assert vercmp('1.0.alpha', '1.0.0') == -1
    # alpha segments sort before numeric segments
    assert vercmp('a', '1') == -1
    assert vercmp('1.0.alpha', '1.0.1') == -1


def test_parse_relation():
    assert parse_relation('foo') == ('foo', None, None)
    assert parse_relation('foo>=1.2-3') == ('foo', '>=', '1.2-3')
    assert parse_relation('libacl.so=1-64') == ('libacl.so', '=', '1-64')
    # trailing comma is malformed, not silently stripped
    assert parse_relation('python>=3.3,') is None
    assert parse_relation('nextcloud>=') is None
    assert parse_relation('git npm findutils') is None
    assert parse_relation('') is None
    assert parse_relation('foo>=$pkgver') is None


def test_parse_provide_only_equals():
    assert parse_provide('foo') == ('foo', None)
    assert parse_provide('foo=1.0') == ('foo', '1.0')
    assert parse_provide('foo>=1.0') is None
    assert parse_provide('foo<2') is None


PROV = {
    'glibc': [('glibc', '2.42-1', 'official')],
    'java-runtime': [('jdk21-openjdk', '21', 'official'),
                     ('jdk-openjdk', None, 'official')],
    'virtual-unversioned': [('somepkg', None, 'aur')],
    'base-devel': [('group:base-devel', None, 'group')],
}


def test_unversioned_provide_does_not_satisfy_versioned_dep():
    r = check_relation('virtual-unversioned>=1.0', PROV)
    assert r['status'] == 'unsatisfied_version'
    assert check_relation('virtual-unversioned', PROV)['status'] == 'satisfied'


def test_versioned_provide_satisfies():
    r = check_relation('java-runtime=21', PROV)
    assert r['status'] == 'satisfied' and r['provider'] == 'jdk21-openjdk'


def test_group_dep_satisfied():
    assert check_relation('base-devel', PROV)['status'] == 'satisfied'


def test_missing_vs_version():
    assert check_relation('nope', PROV)['status'] == 'unsatisfied_missing'
    assert check_relation('glibc>=99', PROV)['status'] == 'unsatisfied_version'


def test_classify_strict_resolved_indeterminate():
    pkg = {'Name': 'x', 'Depends': ['glibc'], 'MakeDepends': ['nope']}
    assert classify_package(pkg, PROV)['class'] == 'strict'
    pkg = {'Name': 'x', 'Depends': ['glibc']}
    assert classify_package(pkg, PROV)['class'] == 'resolved'
    pkg = {'Name': 'x', 'Depends': ['glibc', 'foo>=']}
    assert classify_package(pkg, PROV)['class'] == 'indeterminate'
    pkg = {'Name': 'x'}
    assert classify_package(pkg, PROV)['class'] == 'no_hard_deps'


def test_classify_dep_fields():
    pkg = {'Name': 'x', 'Depends': ['glibc'], 'CheckDepends': ['nope']}
    assert classify_package(pkg, PROV)['class'] == 'resolved'
    r = classify_package(pkg, PROV,
                         dep_fields=('Depends', 'CheckDepends'))
    assert r['class'] == 'strict'
```

## tests/test_cli_analyze.py
```python
import gzip
import json
import os
import sys
import tarfile
import io

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))

from aur_unsat.cli import main  # noqa: E402
from analyze import build_summary  # noqa: E402


def _make_snapshot(tmp):
    aur = [
        {'Name': 'goodpkg', 'Version': '1.0-1', 'Maintainer': 'a',
         'Depends': ['glibc']},
        {'Name': 'badpkg', 'Version': '1.0-1', 'Maintainer': 'b',
         'Depends': ['does-not-exist']},
        {'Name': 'weirdpkg', 'Version': '1.0-1', 'Maintainer': 'c',
         'Depends': ['glibc', 'foo>=']},
    ]
    with gzip.open(os.path.join(tmp, 'aur-meta-ext.json.gz'), 'wt') as f:
        json.dump(aur, f)
    desc = '%NAME%\nglibc\n\n%VERSION%\n2.42-1\n\n%GROUPS%\nbase-devel\n'
    for repo in ('core', 'extra', 'multilib'):
        with tarfile.open(os.path.join(tmp, f'{repo}.db.tar.gz'),
                          'w:gz') as tf:
            data = desc.encode() if repo == 'core' else b''
            if data:
                info = tarfile.TarInfo('glibc-2.42-1/desc')
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
    return tmp


def test_cli_exit_codes(tmp_path, capsys):
    d = _make_snapshot(str(tmp_path))
    assert main(['goodpkg', '--data-dir', d, '--no-fetch']) == 0
    assert main(['badpkg', '--data-dir', d, '--no-fetch']) == 1
    assert main(['weirdpkg', '--data-dir', d, '--no-fetch']) == 2
    assert main(['missing', '--data-dir', d, '--no-fetch']) == 2
    out = capsys.readouterr().out
    assert 'strict' in out


def test_cli_json(tmp_path, capsys):
    d = _make_snapshot(str(tmp_path))
    assert main(['badpkg', '--data-dir', d, '--no-fetch',
                 '--json']) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload['class'] == 'strict'
    assert payload['unsatisfied'][0]['relation'] == 'does-not-exist'


def _pkg(name, maintainer='m', **kw):
    p = {'Name': name, 'PackageBase': name, 'Version': '1.0-1',
         'Maintainer': maintainer, 'LastModified': 1767225600,
         'NumVotes': 0, 'Popularity': 0.0, 'OutOfDate': None}
    p.update(kw)
    return p


def test_analyze_end_to_end():
    official = [{'name': 'glibc', 'version': '2.42-1',
                 'provides': [], 'groups': ['base-devel'],
                 'repo': 'core'}]
    aur = [
        # strict via same missing name in both fields + interval:
        # dep-name count must de-duplicate to 1 package
        _pkg('badpkg', Depends=['zig>=0.13', 'zig<0.14'],
             MakeDepends=['zig']),
        _pkg('goodpkg', Depends=['glibc']),
        # only CheckDepends: enters with_checkdepends denominator
        _pkg('checkonly', CheckDepends=['does-not-exist']),
        # depends on strict badpkg by exact name, no alternative
        _pkg('exposed', Depends=['badpkg']),
        # depends on a name also provided by a non-strict package
        _pkg('altprovider', Provides=['shared=1.0'], Depends=['glibc']),
        _pkg('strictshared', Provides=['shared=1.0'],
             Depends=['does-not-exist']),
        _pkg('notexposed', Depends=['shared']),
        # orphan strict still counts for transitive exposure
        _pkg('orphanstrict', maintainer=None, Depends=['does-not-exist']),
        _pkg('orphanexposed', Depends=['orphanstrict']),
    ]
    audit = {'seed': 1, 'n': 2, 'agree': 2,
             'annotator': 'single, LLM-assisted',
             'composition': {'strict': 1, 'resolved': 1}}
    s, records = build_summary(aur, official, [], audit=audit,
                               sources={})
    assert s['headline']['n'] == 7  # checkonly not eligible
    assert s['headline']['k'] == 2  # badpkg + strictshared
    top = dict(s['decomposition']['top_unsatisfied_dep_names_packages'])
    assert top['zig'] == 1
    wc = s['sensitivities']['with_checkdepends']
    assert wc['n'] == 8 and wc['k'] == 3  # checkonly now in frame
    tr = s['sensitivities'][
        'transitive_exposure_resolved_depending_on_strict']
    assert tr['k'] == 2  # exposed + orphanexposed, not notexposed
    # audit block re-embedded, pilot recomputed not hard-coded
    assert s['audit']['n'] == 2 and s['audit']['agree'] == 2
    assert s['pilot']['sample_maintained'] == 8
    assert len(records) == len(aur)


def test_summary_single_source():
    root = os.path.join(os.path.dirname(__file__), '..')
    path = os.path.join(root, 'results', 'summary.json')
    if not os.path.exists(path):
        return
    s = json.load(open(path))
    h = s['headline']
    assert abs(h['pct'] - 100.0 * h['k'] / h['n']) < 0.001
    for key in ('orphans_only', 'with_checkdepends', 'with_testing_repos',
                'missing_only_strict', 'packagebase_level'):
        assert key in s['sensitivities']
    assert s['audit']['n'] == 60
    # testing-repo source hashes recorded
    for fn in ('core-testing.db.tar.gz', 'extra-testing.db.tar.gz',
               'multilib-testing.db.tar.gz'):
        assert fn in s['sources'] and s['sources'][fn]['sha256']
```

## scripts/fetch.py
```python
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
```

## src/aur_unsat/universe.py
```python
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
```

## scripts/verify_all.py
```python
"""Verify summary.json internal consistency and that paper/docs
numbers match it. Prints ALL PASS or fails with assertion."""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s = json.load(open(os.path.join(ROOT, 'results', 'summary.json')))

h = s['headline']
assert abs(h['pct'] - 100.0 * h['k'] / h['n']) < 0.001, 'headline pct'
d = s['decomposition']
assert d['missing_only'] + d['version_involved'] == h['k']
assert d['depends_field_strict'] + d['makedepends_field_strict'] \
    - d['both_fields_strict'] == h['k']
assert d['top10_maintainers_strict_k'] == sum(
    c for _m, c in d['top_strict_maintainers'])
by = s['sensitivities']['by_year']
assert sum(v['k'] for v in by.values()) == h['k'], 'by_year k sum'
assert sum(v['n'] for v in by.values()) == h['n'], 'by_year n sum'
for key in ('orphans_included', 'orphans_only', 'modified_2025_plus',
            'depends_only', 'makedepends_only', 'with_checkdepends',
            'missing_only_strict', 'with_testing_repos',
            'excluding_out_of_date', 'leave_largest_maintainer_out',
            'packagebase_level', 'excluding_soname_abi_only_strict'):
    v = s['sensitivities'][key]
    assert abs(v['pct'] - 100.0 * v['k'] / v['n']) < 0.001, key
# with_checkdepends denominator covers all maintained with any of
# Depends/MakeDepends/CheckDepends: >= headline denominator
assert s['sensitivities']['with_checkdepends']['n'] >= h['n']
# testing source hashes present
for fn in ('core-testing.db.tar.gz', 'extra-testing.db.tar.gz',
           'multilib-testing.db.tar.gz'):
    assert s['sources'][fn]['sha256'], fn
assert s['audit']['n'] == 60 and s['audit']['agree'] == 60
audit = json.load(open(os.path.join(ROOT, 'results',
                                    'manual_audit.json')))
assert len(audit['cases']) == 60
assert len({c['note'] for c in audit['cases']}) == 60, 'audit notes unique'
assert 'r2_recheck' in audit

# every headline/decomposition/sensitivity number quoted in the
# paper and results summary must match summary.json formatting
tex = open(os.path.join(ROOT, 'paper', 'paper.tex')).read()
res = open(os.path.join(ROOT, 'RESULTS_SUMMARY.md')).read()
readme = open(os.path.join(ROOT, 'README.md')).read()


def fmt_k(k):
    return f'{k:,}'


def fmt_pct(p):
    return f'{p:.2f}'


tokens = [
    fmt_k(h['k']), fmt_k(h['n']), fmt_pct(h['pct']),
    fmt_k(d['missing_only']), fmt_k(d['version_involved']),
    fmt_k(d['depends_field_strict']),
    fmt_k(d['makedepends_field_strict']),
    fmt_k(s['frame']['indeterminate_eligible']),
    fmt_pct(s['sensitivities']['orphans_only']['pct']),
    fmt_pct(s['sensitivities']['by_year']['2026']['pct']),
    fmt_pct(s['sensitivities']['with_checkdepends']['pct']),
    fmt_k(s['sensitivities']['with_checkdepends']['k']),
    fmt_k(s['sensitivities']['with_checkdepends']['n']),
    fmt_k(s['sensitivities'][
        'transitive_exposure_resolved_depending_on_strict']['k']),
    'r-seqinfo', '513', '19.0',
]
for token in tokens:
    assert token in tex, f'paper missing {token}'
    assert token in res, f'results missing {token}'
assert fmt_k(h['k']) in readme and fmt_pct(h['pct']) in readme
# stale R1 numbers must not re-enter as current claims (878/297 may
# appear only in the disclosed R1->R2 delta sentences)
for doc, name in ((tex, 'paper'), (res, 'results')):
    for line in doc.splitlines():
        if '878' in line:
            assert any(w in line for w in
                       ('R1', 'earlier', 'reported', 'rightarrow',
                        '878 strict', '→')), (name, line)
# no unescaped % in tex body text (comments excluded)
for line in tex.splitlines():
    stripped = re.sub(r'\\%', '', line)
    assert '%' not in stripped, f'unescaped %: {line}'
# citations all defined and used
cited = set()
for m in re.findall(r'\\cite\{([^}]+)\}', tex):
    cited.update(x.strip() for x in m.split(','))
defined = set(re.findall(r'\\bibitem\{([^}]+)\}', tex))
assert cited == defined, (cited, defined)
print('ALL PASS')
```

## results/manual_audit.json
```json
{
 "seed": 9503,
 "n": 60,
 "agree": 60,
 "annotator": "single, LLM-assisted",
 "composition": {
  "strict": 30,
  "resolved": 20,
  "indeterminate": 10
 },
 "cases": [
  {
   "name": "supysonic-git",
   "class": "strict",
   "maintainer": "bryn",
   "year": 2023,
   "agree": true,
   "note": "python-pony absent from official+AUR provider names; other 8 deps resolve. Strict correct; a deleted/renamed AUR python lib is the plausible cause."
  },
  {
   "name": "python-ytsaurus-yson",
   "class": "strict",
   "maintainer": "daskol",
   "year": 2023,
   "agree": true,
   "note": "Both ytsaurus-client and llvm14-libs missing; llvm14-libs was dropped from official repos long ago. Strict correct, package also out-of-date flagged."
  },
  {
   "name": "eac-reboot-entry",
   "class": "strict",
   "maintainer": "darkmagicsauce",
   "year": 2026,
   "agree": true,
   "note": "Only an unversioned provide of cachyos-settings exists, so >=1.4.5 cannot be satisfied under pacman semantics. Strict correct for official+AUR universe; would resolve on CachyOS unofficial repo, disclosed non-claim."
  },
  {
   "name": "ohsnapmod-otb",
   "class": "strict",
   "maintainer": "axml",
   "year": 2024,
   "agree": true,
   "note": "fonttosfnt-git missing; no provider. Strict correct."
  },
  {
   "name": "mopidy-beets",
   "class": "strict",
   "maintainer": "Freso",
   "year": 2026,
   "agree": true,
   "note": "mopidy candidate 4.0.0a2-2 is an alpha prerelease sorting below 4.0.0, so >=4.0.0 fails. Strict correct and a good vercmp edge case."
  },
  {
   "name": "python-sphinx-copybutton-doc",
   "class": "strict",
   "maintainer": "Universebenzene",
   "year": 2022,
   "agree": true,
   "note": "Split doc package pins python-sphinx-copybutton=0.5.1 but sibling is at 0.5.2-5; exact-pin lag. Strict correct at snapshot."
  },
  {
   "name": "python-robotframework-allure",
   "class": "strict",
   "maintainer": "merzlyakov",
   "year": 2018,
   "agree": true,
   "note": "python-allure-commons pinned =2.5.3, available 2.16.2-1. Strict correct; untouched since 2018 despite having a maintainer."
  },
  {
   "name": "mvfst",
   "class": "strict",
   "maintainer": "envolution",
   "year": 2025,
   "agree": true,
   "note": "folly exact pin 2025.11.24.00 vs official 2026.11.23.00-1; Facebook stack exact-pin churn. Strict correct."
  },
  {
   "name": "adpeas-git",
   "class": "strict",
   "maintainer": "killab33z",
   "year": 2025,
   "agree": true,
   "note": "certipy missing from universe. Strict correct."
  },
  {
   "name": "python-transformer-debugger",
   "class": "strict",
   "maintainer": "daskol",
   "year": 2024,
   "agree": true,
   "note": "python-torch, python-boostedblob and python-uvicorn all missing (official names differ, e.g. python-pytorch). Strict correct."
  },
  {
   "name": "python-autodiff",
   "class": "strict",
   "maintainer": "carlosal1015",
   "year": 2026,
   "agree": true,
   "note": "eigen3 missing; official package is now named eigen with no eigen3 provide. Strict correct, classic rename breakage."
  },
  {
   "name": "maui-shell-git",
   "class": "strict",
   "maintainer": "FabioLolix",
   "year": 2024,
   "agree": true,
   "note": "kinit and qt6-quickcontrols2 missing (KF6/Qt6 renames). Strict correct."
  },
  {
   "name": "nginx-mod-echo-git",
   "class": "strict",
   "maintainer": "funilrys",
   "year": 2024,
   "agree": true,
   "note": "nginx module pinned nginx=1.24.0 vs official 1.30.9-1. Strict correct; module ABI pinning makes this structural."
  },
  {
   "name": "plowshare-git",
   "class": "strict",
   "maintainer": "stepankapetrova",
   "year": 2026,
   "agree": true,
   "note": "js185 missing; old SpiderMonkey package gone. Strict correct despite 26 votes and 2026 modification."
  },
  {
   "name": "fizz",
   "class": "strict",
   "maintainer": "MrAnno",
   "year": 2025,
   "agree": true,
   "note": "Same folly exact-pin failure as mvfst. Strict correct."
  },
  {
   "name": "switchboard-plug-a11y-git",
   "class": "strict",
   "maintainer": "SolarAquarion",
   "year": 2021,
   "agree": true,
   "note": "libswitchboard-2.0.so and granite-git both missing; elementary OS stack absent. Strict correct."
  },
  {
   "name": "mimaflux",
   "class": "strict",
   "maintainer": "Ordoviz",
   "year": 2024,
   "agree": true,
   "note": "gradle<9 vs official 9.9.3-1. Strict correct."
  },
  {
   "name": "haskell-ghc-vis",
   "class": "strict",
   "maintainer": "mane.andrea",
   "year": 2022,
   "agree": true,
   "note": "haskell-gtk3 missing. Strict correct."
  },
  {
   "name": "r-tadar",
   "class": "strict",
   "maintainer": "pekkarr",
   "year": 2026,
   "agree": true,
   "note": "r-seqinfo missing; this is the single largest missing dep name in the census (61 packages), mostly BioArchLinux r-* packages. Strict correct."
  },
  {
   "name": "gsequencer",
   "class": "strict",
   "maintainer": "jkraehemann",
   "year": 2024,
   "agree": true,
   "note": "libgdk-4.so missing as a provided soname name. Strict correct under declared-name semantics."
  },
  {
   "name": "deepin-movie-git",
   "class": "strict",
   "maintainer": "justforlxz",
   "year": 2022,
   "agree": true,
   "note": "qtmpris missing. Strict correct."
  },
  {
   "name": "flite-cmu-us-rms",
   "class": "strict",
   "maintainer": "dodomorandi",
   "year": 2020,
   "agree": true,
   "note": "flite=2.1 pin vs candidates 1.4 (provide) and 2.2-2. Strict correct."
  },
  {
   "name": "cardano-wallet-bin",
   "class": "strict",
   "maintainer": "annikkitikkanen",
   "year": 2026,
   "agree": true,
   "note": "cardano-node=1.33.0 pin vs 11.1.3 available. Strict correct; extreme version lag in a 2026-modified package."
  },
  {
   "name": "drbd-dkms-git",
   "class": "strict",
   "maintainer": "rp9",
   "year": 2018,
   "agree": true,
   "note": "drbd-utils>=9.3.1 has no provider at all. Strict correct."
  },
  {
   "name": "fb303",
   "class": "strict",
   "maintainer": "envolution",
   "year": 2025,
   "agree": true,
   "note": "folly and mvfst exact pins both behind official/AUR versions. Strict correct."
  },
  {
   "name": "gftp-smb-git",
   "class": "strict",
   "maintainer": "sfs",
   "year": 2026,
   "agree": true,
   "note": "libsmb2 missing. Strict correct."
  },
  {
   "name": "python-requests-html",
   "class": "strict",
   "maintainer": "robertfoster",
   "year": 2026,
   "agree": true,
   "note": "python-pyppeteer missing. Strict correct."
  },
  {
   "name": "linux-stub-headers",
   "class": "strict",
   "maintainer": "emile",
   "year": 2026,
   "agree": true,
   "note": "lbgcc missing among 27 deps; obscure name with no provider. Strict correct."
  },
  {
   "name": "rodeo",
   "class": "strict",
   "maintainer": "chendaniely",
   "year": 2017,
   "agree": true,
   "note": "jupyter missing as a package name (split into jupyter-* packages). Strict correct; untouched since 2017."
  },
  {
   "name": "cardwire-git",
   "class": "strict",
   "maintainer": "luytan",
   "year": 2026,
   "agree": true,
   "note": "rust-srclibxcb missing. Strict correct."
  },
  {
   "name": "llvm-ocaml-git",
   "class": "resolved",
   "maintainer": "rjahanbakhshi",
   "year": 2024,
   "agree": true,
   "note": "Resolved: 27 deps, exact llvm-git pin matches AUR llvm-git, rest official/AUR. Agree."
  },
  {
   "name": "perl-mojo-pg",
   "class": "resolved",
   "maintainer": "CommodoreCrunch",
   "year": 2026,
   "agree": true,
   "note": "Resolved: versioned perl deps satisfied by official and AUR perl packages. Agree."
  },
  {
   "name": "lpub3d-appimage",
   "class": "resolved",
   "maintainer": "puk",
   "year": 2025,
   "agree": true,
   "note": "Resolved: single dep fuse2 official. Agree."
  },
  {
   "name": "card-mayor",
   "class": "resolved",
   "maintainer": "rhbvkleef",
   "year": 2018,
   "agree": true,
   "note": "Resolved: love>=11.0 official. Agree."
  },
  {
   "name": "forum-scout-qt",
   "class": "resolved",
   "maintainer": "musdus",
   "year": 2026,
   "agree": true,
   "note": "Resolved: python-pyqt6 and python-requests official. Agree."
  },
  {
   "name": "zigbee2mqtt-git",
   "class": "resolved",
   "maintainer": "AlD",
   "year": 2026,
   "agree": true,
   "note": "Resolved: nodejs/typescript/npm/pnpm/python official. Agree."
  },
  {
   "name": "salwyrr",
   "class": "resolved",
   "maintainer": "kitic",
   "year": 2026,
   "agree": true,
   "note": "Resolved: java-environment virtual provided by jdk-openjdk. Agree; virtual provide handling correct."
  },
  {
   "name": "lazystash",
   "class": "resolved",
   "maintainer": "lmartinez-dev",
   "year": 2026,
   "agree": true,
   "note": "Resolved: go provided by gcc-go official. Agree."
  },
  {
   "name": "vibestreamer-bin",
   "class": "resolved",
   "maintainer": "krmmyvz",
   "year": 2026,
   "agree": true,
   "note": "Resolved: qt6-base/qt6-svg/mpv/zlib official. Agree."
  },
  {
   "name": "natron-git",
   "class": "resolved",
   "maintainer": "tecnotercio",
   "year": 2024,
   "agree": true,
   "note": "Resolved: all five deps are AUR -git packages that exist. Agree; AUR-on-AUR resolution counted, as frozen."
  },
  {
   "name": "rkimer",
   "class": "resolved",
   "maintainer": "CodeLog",
   "year": 2022,
   "agree": true,
   "note": "Resolved: jdk-openjdk and gradle official. Agree."
  },
  {
   "name": "microfetch",
   "class": "resolved",
   "maintainer": "comradeps2",
   "year": 2025,
   "agree": true,
   "note": "Resolved: python official. Agree."
  },
  {
   "name": "plank-theme-nordic-snow-git",
   "class": "resolved",
   "maintainer": "McQueen",
   "year": 2022,
   "agree": true,
   "note": "Resolved: plank and git official. Agree."
  },
  {
   "name": "aimp-skin-sharp-gf-777",
   "class": "resolved",
   "maintainer": "badcast",
   "year": 2026,
   "agree": true,
   "note": "Resolved: aimp from AUR, libarchive official. Agree."
  },
  {
   "name": "journey-cloud",
   "class": "resolved",
   "maintainer": "HaoZeke",
   "year": 2026,
   "agree": true,
   "note": "Resolved: eight official desktop libs. Agree."
  },
  {
   "name": "unmined-gui",
   "class": "resolved",
   "maintainer": "lapsus",
   "year": 2026,
   "agree": true,
   "note": "Resolved: fontconfig/libgcc/libstdc++/glibc/zstd official; soname-style names are real package names here. Agree."
  },
  {
   "name": "python-ipaddress",
   "class": "resolved",
   "maintainer": "meanjollies",
   "year": 2025,
   "agree": true,
   "note": "Resolved: python and python-setuptools official. Agree."
  },
  {
   "name": "ktlsp",
   "class": "resolved",
   "maintainer": "winlogon",
   "year": 2026,
   "agree": true,
   "note": "Resolved: java-runtime=21 and java-environment=21 both provided versioned by jdk21-openjdk. Agree; versioned virtual provide correct."
  },
  {
   "name": "perl-markdown-pod",
   "class": "resolved",
   "maintainer": "dringsim",
   "year": 2025,
   "agree": true,
   "note": "Resolved: perl core provides (perl-getopt-long, perl-constant via perl) plus AUR perl modules. Agree."
  },
  {
   "name": "highlight-stderr",
   "class": "resolved",
   "maintainer": "baodrate",
   "year": 2023,
   "agree": true,
   "note": "Resolved: cargo provided by rust official. Agree."
  },
  {
   "name": "nextcloud-app-calendar_resource_management",
   "class": "indeterminate",
   "maintainer": "sergej",
   "year": 2026,
   "agree": true,
   "note": "Indeterminate: calendar_resource_management declares nextcloud>= and nextcloud< with empty versions (unexpanded SRCINFO variables). Correctly not strict."
  },
  {
   "name": "nginx-mod-slowfs-cache",
   "class": "indeterminate",
   "maintainer": "Martchus",
   "year": 2025,
   "agree": true,
   "note": "Indeterminate: nginx= with empty version (module built against a variable nginx version). Correctly not strict."
  },
  {
   "name": "nextcloud-app-maps",
   "class": "indeterminate",
   "maintainer": "sergej",
   "year": 2026,
   "agree": true,
   "note": "Indeterminate: maps app has the same empty nextcloud bounds; other deps resolve. Correctly not strict."
  },
  {
   "name": "nextcloud-app-music",
   "class": "indeterminate",
   "maintainer": "kauron",
   "year": 2026,
   "agree": true,
   "note": "Indeterminate: music app empty nextcloud bounds, maintainer kauron. Correctly not strict."
  },
  {
   "name": "readeef-client-git",
   "class": "indeterminate",
   "maintainer": "urandom",
   "year": 2017,
   "agree": true,
   "note": "Indeterminate: 'git npm findutils' is one space-joined string, unparseable as a single relation. Correctly not strict."
  },
  {
   "name": "nextcloud-app-cospend",
   "class": "indeterminate",
   "maintainer": "kauron",
   "year": 2026,
   "agree": true,
   "note": "Indeterminate: cospend empty nextcloud bounds among 7 deps. Correctly not strict."
  },
  {
   "name": "nextcloud-app-polls",
   "class": "indeterminate",
   "maintainer": "kauron",
   "year": 2026,
   "agree": true,
   "note": "Indeterminate: polls empty nextcloud bounds, 1 vote. Correctly not strict."
  },
  {
   "name": "dab-scanner",
   "class": "indeterminate",
   "maintainer": "rern",
   "year": 2023,
   "agree": true,
   "note": "Indeterminate: gcc>= and gcc-libs>= empty versions. Correctly not strict."
  },
  {
   "name": "nginx-mod-upload-progress",
   "class": "indeterminate",
   "maintainer": "Martchus",
   "year": 2025,
   "agree": true,
   "note": "Indeterminate: upload-progress module also nginx= empty. Correctly not strict."
  },
  {
   "name": "nextcloud-app-phonetrack",
   "class": "indeterminate",
   "maintainer": "kauron",
   "year": 2026,
   "agree": true,
   "note": "Indeterminate: phonetrack empty nextcloud bounds. Correctly not strict."
  }
 ],
 "r2_recheck": "All 60 cases re-checked against R2 census classes (libalpm vercmp, trailing-comma malformed); classes unchanged, 60/60 still agree."
}```
