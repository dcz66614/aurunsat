"""Deterministic release zip (sorted entries, fixed timestamps)."""
import hashlib
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INCLUDE = [
    'README.md', 'LICENSE', 'SPEC_FREEZE.md', 'NOVELTY_REVIEW.md',
    'RESULTS_SUMMARY.md', 'UNIT_TEST_REPORT.md', 'pyproject.toml',
    'src/aur_unsat/__init__.py', 'src/aur_unsat/core.py',
    'src/aur_unsat/cli.py', 'src/aur_unsat/universe.py',
    'scripts/fetch.py', 'scripts/analyze.py',
    'scripts/build_figures.py', 'scripts/verify_all.py',
    'scripts/package_release.py',
    'tests/test_core.py', 'tests/test_cli_analyze.py',
    'results/summary.json', 'results/manual_audit.json',
    'results/audit_selection.json',
    'data/records.jsonl.gz',
    'figures/fig1_by_year.pdf', 'figures/fig1_by_year.png',
    'figures/fig2_top_deps.pdf', 'figures/fig2_top_deps.png',
    'paper/paper.tex', 'paper/paper.pdf',
    'review/FINAL_VERDICT_R1.md', 'review/FINAL_VERDICT_R2.md',
]


def build(out):
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel in sorted(INCLUDE):
            path = os.path.join(ROOT, rel)
            if not os.path.exists(path):
                raise SystemExit(f'missing {rel}')
            info = zipfile.ZipInfo(rel, date_time=(2026, 12, 25, 0, 0, 0))
            info.external_attr = 0o644 << 16
            with open(path, 'rb') as f:
                z.writestr(info, f.read())
    data = open(out, 'rb').read()
    return len(INCLUDE), len(data), hashlib.sha256(data).hexdigest()


if __name__ == '__main__':
    os.makedirs(os.path.join(ROOT, 'release'), exist_ok=True)
    out = os.path.join(ROOT, 'release', 'P095_RELEASE.zip')
    n, size, sha = build(out)
    n2, size2, sha2 = build(out + '.tmp')
    assert sha == sha2, 'non-deterministic zip'
    os.remove(out + '.tmp')
    info = f'entries={n} bytes={size} sha256={sha}\n'
    open(os.path.join(ROOT, 'release', 'RELEASE_INFO.txt'), 'w').write(info)
    print(info)
