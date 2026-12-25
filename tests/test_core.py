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
