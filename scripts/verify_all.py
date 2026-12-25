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
novelty = open(os.path.join(ROOT, 'NOVELTY_REVIEW.md')).read()
assert f"{s['frame']['malformed_relations_eligible']} relations / " \
    f"{s['frame']['indeterminate_eligible']} eligible packages" in novelty, 'novelty malformed counts'
assert '37 relations / 20 eligible' not in novelty, 'stale novelty counts'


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
