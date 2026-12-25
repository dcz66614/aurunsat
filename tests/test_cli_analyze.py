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
