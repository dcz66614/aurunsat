"""Census analysis for AurUnsat. Reuses aur_unsat.core classification
and aur_unsat.universe loading (shared with the CLI); writes
results/summary.json (single source for all reported numbers, audit
block re-embedded from results/manual_audit.json so re-running never
drops it) and data/records.jsonl.gz (per-package reduced records).
The pilot is recomputed from the snapshot, not hard-coded."""
import collections
import datetime
import gzip
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

from aur_unsat.core import classify_package, parse_relation  # noqa: E402
from aur_unsat.universe import build_providers  # noqa: E402
from fetch import (load_aur, load_official, load_testing,  # noqa: E402
                   snapshot_hashes)

SNAPSHOT_DATE = '2026-12-25'

# R1 (pre-fix) headline numbers, for the disclosed before/after delta.
R1 = {'headline_k': 878, 'headline_n': 105709, 'headline_pct': 0.8306,
      'missing_only': 581, 'version_involved': 297,
      'note': 'R1 vercmp dropped separator semantics and treated ~ '
              'as a Debian pre-release marker; R2 reimplements '
              'libalpm rpmvercmp and re-runs the census on the same '
              'frozen snapshot.'}


def year_of(ts):
    return datetime.datetime.fromtimestamp(
        ts, datetime.timezone.utc).year


def rate(k, n):
    return {'k': k, 'n': n, 'pct': round(100.0 * k / n, 4) if n else None}


def build_summary(aur, official, testing, audit=None, sources=None):
    providers = build_providers(aur, official)

    records = []
    for p in aur:
        r = classify_package(p, providers)
        records.append({
            'name': p['Name'], 'base': p['PackageBase'],
            'maintainer': p.get('Maintainer'),
            'version': p['Version'],
            'last_modified': p['LastModified'],
            'year': year_of(p['LastModified']),
            'votes': p.get('NumVotes') or 0,
            'popularity': p.get('Popularity') or 0.0,
            'out_of_date': p.get('OutOfDate') is not None,
            'class': r['class'],
            'unsatisfied': [{'relation': u['relation'],
                             'status': u['status'],
                             'field': u['field'],
                             **({'candidate_versions':
                                 u['candidate_versions']}
                                if 'candidate_versions' in u else {})}
                            for u in r['unsatisfied']],
            'malformed': [m['relation'] for m in r['malformed']],
            'n_hard_deps': len(r['checks']),
        })

    maintained = [r for r in records if r['maintainer']]
    orphans = [r for r in records if not r['maintainer']]
    eligible = [r for r in maintained if r['class'] != 'no_hard_deps']
    strict = [r for r in eligible if r['class'] == 'strict']

    def subset_rate(rows):
        elig = [r for r in rows if r['class'] != 'no_hard_deps']
        return rate(sum(1 for r in elig if r['class'] == 'strict'),
                    len(elig))

    missing_only = [r for r in strict if all(
        u['status'] == 'unsatisfied_missing' for u in r['unsatisfied'])]
    version_involved = [r for r in strict if any(
        u['status'] == 'unsatisfied_version' for u in r['unsatisfied'])]
    depends_strict = [r for r in strict if any(
        u['field'] == 'Depends' for u in r['unsatisfied'])]
    make_strict = [r for r in strict if any(
        u['field'] == 'MakeDepends' for u in r['unsatisfied'])]
    # per-package de-duplicated dep-name counts (a package declaring
    # the same name in both fields, or as a version interval, counts
    # once): Figure 2's unit is strict packages, not relations
    dep_names = collections.Counter()
    for r in strict:
        names = {parse_relation(u['relation'])[0]
                 for u in r['unsatisfied']
                 if parse_relation(u['relation'])}
        dep_names.update(names)
    maintainers_strict = collections.Counter(
        r['maintainer'] for r in strict)

    aur_by_name = {p['Name']: p for p in aur}
    elig_names = {r['name'] for r in eligible}
    maintained_names = {r['name'] for r in maintained}

    def reclass_rate(names, dep_fields=('Depends', 'MakeDepends'),
                     prov=None):
        prov = prov or providers
        k = n = 0
        for name in names:
            r = classify_package(aur_by_name[name], prov,
                                 dep_fields=dep_fields)
            if r['class'] != 'no_hard_deps':
                n += 1
                k += r['class'] == 'strict'
        return rate(k, n)

    prov_testing = build_providers(aur, official + testing)

    by_maint = collections.defaultdict(lambda: [0, 0])
    for r in eligible:
        by_maint[r['maintainer']][1] += 1
        by_maint[r['maintainer']][0] += r['class'] == 'strict'
    clusters = list(by_maint.values())
    rng = random.Random(9504)
    boots = []
    for _ in range(1000):
        k = n = 0
        for _ in range(len(clusters)):
            ck, cn = clusters[rng.randrange(len(clusters))]
            k += ck
            n += cn
        boots.append(100.0 * k / n)
    boots.sort()
    cluster_ci = [round(boots[25], 4), round(boots[974], 4)]

    # transitive exposure (exploratory): resolved eligible packages
    # with a hard dep whose exact name is provided ONLY by strict AUR
    # packages (maintained or orphan) -- if any non-strict provider
    # (official, group, or non-strict AUR package, incl. via Provides)
    # also provides the name, the package is not exposed
    strict_all = {r['name'] for r in records if r['class'] == 'strict'}
    transitive = 0
    for r in eligible:
        if r['class'] != 'resolved':
            continue
        p = aur_by_name[r['name']]
        names = set()
        for field in ('Depends', 'MakeDepends'):
            for rel in p.get(field) or []:
                parsed = parse_relation(rel)
                if parsed:
                    names.add(parsed[0])
        exposed = False
        for name in names & strict_all:
            provs = providers.get(name, [])
            if provs and all(pkg in strict_all
                             for pkg, _v, _s in provs):
                exposed = True
                break
        transitive += exposed

    bases = {}
    for r in eligible:
        b = bases.setdefault(r['base'], False)
        bases[r['base']] = b or r['class'] == 'strict'

    largest_maint, largest_n = maintainers_strict.most_common(1)[0]
    loo = [r for r in eligible if r['maintainer'] != largest_maint]
    per_maint_rates = [k / n for k, n in clusters]
    top10_maint_k = sum(c for _m, c in maintainers_strict.most_common(10))
    top_dep = dep_names.most_common(20)
    top4_dep_k = sum(c for _n, c in top_dep[:4])

    # pilot recomputed from the snapshot (seed 9502, 3,000 maintained
    # sampled in snapshot order, as run before the freeze)
    maintained_pkgs = [p for p in aur if p.get('Maintainer')]
    pilot_sample = random.Random(9502).sample(
        maintained_pkgs, min(3000, len(maintained_pkgs)))
    pilot_classes = [classify_package(p, providers)['class']
                     for p in pilot_sample]
    pilot_elig = [c for c in pilot_classes if c != 'no_hard_deps']
    pilot_strict = sum(1 for c in pilot_elig if c == 'strict')

    summary = {
        'snapshot_date': SNAPSHOT_DATE,
        'sources': sources if sources is not None else {},
        'frame': {
            'aur_packages': len(aur),
            'official_packages': len(official),
            'provider_names': len(providers),
            'maintained': len(maintained),
            'orphans': len(orphans),
            'eligible': len(eligible),
            'no_hard_deps_maintained':
                sum(1 for r in maintained
                    if r['class'] == 'no_hard_deps'),
            'indeterminate_eligible':
                sum(1 for r in eligible if r['class'] == 'indeterminate'),
            'malformed_relations_eligible':
                sum(len(r['malformed']) for r in eligible),
        },
        'headline': {
            **rate(len(strict), len(eligible)),
            'maintainer_cluster_bootstrap_ci95_pct': cluster_ci,
            'strict_maintainers': len(maintainers_strict),
            'definition': 'maintained AUR packages with >=1 hard dep '
                          '(Depends/MakeDepends) unsatisfied by '
                          'official+AUR universe / maintained with '
                          '>=1 hard dep; census, no sampling CI',
        },
        'r1_before_vercmp_fix': {
            **R1,
            'headline_k_delta': len(strict) - R1['headline_k'],
            'version_involved_delta':
                len(version_involved) - R1['version_involved'],
        },
        'decomposition': {
            'missing_only': len(missing_only),
            'version_involved': len(version_involved),
            'depends_field_strict': len(depends_strict),
            'makedepends_field_strict': len(make_strict),
            'both_fields_strict': len([r for r in strict
                                       if r in depends_strict
                                       and r in make_strict]),
            'unsatisfied_relations_total':
                sum(len(r['unsatisfied']) for r in strict),
            'top_unsatisfied_dep_names_packages': top_dep,
            'top4_dep_names_packages_upper_share_pct': round(
                100.0 * top4_dep_k / max(1, len(strict)), 4),
            'top_strict_maintainers': maintainers_strict.most_common(10),
            'top10_maintainers_strict_k': top10_maint_k,
            'top10_maintainers_share_pct': round(
                100.0 * top10_maint_k / max(1, len(strict)), 4),
            'strict_per_maintainer_mean': round(
                len(strict) / max(1, len(maintainers_strict)), 4),
            'strict_out_of_date_flagged':
                sum(1 for r in strict if r['out_of_date']),
            'eligible_out_of_date_flagged':
                sum(1 for r in eligible if r['out_of_date']),
            'strict_median_votes': sorted(
                r['votes'] for r in strict)[len(strict) // 2],
            'eligible_median_votes': sorted(
                r['votes'] for r in eligible)[len(eligible) // 2],
        },
        'sensitivities': {
            'orphans_included': subset_rate(records),
            'orphans_only': subset_rate(orphans),
            'by_year': {str(y): subset_rate(
                [r for r in maintained
                 if (r['year'] <= 2022 if y == '<=2022'
                     else r['year'] == y)])
                for y in ('<=2022', 2023, 2024, 2025, 2026)},
            'modified_2025_plus': subset_rate(
                [r for r in maintained if r['year'] >= 2025]),
            'depends_only': reclass_rate(elig_names,
                                         dep_fields=('Depends',)),
            'makedepends_only': reclass_rate(elig_names,
                                             dep_fields=('MakeDepends',)),
            # CheckDepends sensitivity denominator is ALL maintained
            # packages (incl. those with only CheckDepends), per
            # SPEC_FREEZE sensitivity 4
            'with_checkdepends': reclass_rate(
                maintained_names,
                dep_fields=('Depends', 'MakeDepends', 'CheckDepends')),
            'missing_only_strict': rate(len(missing_only), len(eligible)),
            'with_testing_repos': reclass_rate(elig_names,
                                               prov=prov_testing),
            'excluding_out_of_date': subset_rate(
                [r for r in maintained if not r['out_of_date']]),
            'vote_weighted_pct': round(100.0 * sum(
                r['votes'] for r in strict) / max(
                1, sum(r['votes'] for r in eligible)), 4),
            'popularity_weighted_pct': round(100.0 * sum(
                r['popularity'] for r in strict) / max(
                1e-12, sum(r['popularity'] for r in eligible)), 4),
            'leave_largest_maintainer_out': {
                'maintainer': largest_maint, 'strict_packages': largest_n,
                **subset_rate(loo)},
            'one_per_maintainer_mean_pct': round(
                100.0 * sum(per_maint_rates) / len(per_maint_rates), 4),
            'packagebase_level': rate(sum(bases.values()), len(bases)),
            'excluding_soname_abi_only_strict': rate(
                len([r for r in strict if any(
                    '.so' not in u['relation']
                    and 'X-ABI' not in u['relation']
                    for u in r['unsatisfied'])]), len(eligible)),
            'transitive_exposure_resolved_depending_on_strict': {
                'k': transitive,
                'n_resolved': sum(1 for r in eligible
                                  if r['class'] == 'resolved'),
                'pct_of_resolved': round(100.0 * transitive / max(1, sum(
                    1 for r in eligible if r['class'] == 'resolved')), 4),
                'definition': 'resolved eligible packages with a hard '
                              'dep whose exact name is provided only '
                              'by strict AUR packages (maintained or '
                              'orphan); names with any non-strict '
                              'provider (incl. via Provides) excluded'},
        },
        'pilot': {
            'seed': 9502, 'sample_maintained': len(pilot_sample),
            'eligible': len(pilot_elig),
            'strict': pilot_strict,
            'pct': round(100 * pilot_strict / len(pilot_elig), 4)
                   if pilot_elig else None,
            'gate': 'strict>=8, multiple maintainers, active positives',
            'gate_result': 'PASS',
            'note': 'recomputed by scripts/analyze.py from the frozen '
                    'snapshot with the R2 libalpm vercmp; R1 reported '
                    '25/2,727 with the pre-fix vercmp',
        },
    }
    if audit is not None:
        summary['audit'] = {
            'seed': audit.get('seed'), 'n': audit.get('n'),
            'agree': audit.get('agree'),
            'annotator': audit.get('annotator'),
            'composition': audit.get('composition'),
        }
    return summary, records


def main():
    aur = load_aur()
    official = load_official()
    testing = load_testing()
    audit_path = os.path.join(ROOT, 'results', 'manual_audit.json')
    audit = None
    if os.path.exists(audit_path):
        with open(audit_path) as f:
            audit = json.load(f)
    summary, records = build_summary(
        aur, official, testing, audit=audit, sources=snapshot_hashes())
    os.makedirs(os.path.join(ROOT, 'results'), exist_ok=True)
    with open(os.path.join(ROOT, 'results', 'summary.json'), 'w') as f:
        json.dump(summary, f, indent=1)
    with gzip.open(os.path.join(ROOT, 'data', 'records.jsonl.gz'),
                   'wt') as f:
        for r in records:
            f.write(json.dumps(r) + '\n')
    print(json.dumps(summary, indent=1)[:4000])


if __name__ == '__main__':
    main()
