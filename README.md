# AurUnsat

How many maintained Arch User Repository (AUR) packages declare a
hard dependency that nothing in the official Arch repositories or
the AUR itself can satisfy? On the 2026-12-25 snapshot: **857 of
105,709 (0.81%)** maintained packages with hard dependencies. The
residual is diffuse across 513 maintainers (top 10 hold 19.0%),
with some family clusters (r-seqinfo alone touches 61 packages),
and falls with recency (0.62% for packages modified in 2026;
orphans, excluded from the headline, are at 2.05%).

## CLI

```
aur-unsat <package> [--data-dir DIR] [--no-fetch] [--json]
```

Exit 1 if the package is strict (an unsatisfied Depends/MakeDepends
relation), 0 if resolved, 2 if indeterminate/not found/fetch error.
By default it downloads the AUR metadata archive and official repo
databases to a cache dir; `--data-dir data --no-fetch` reproduces
the paper's frozen snapshot classification. The CLI checks packages
already published in the AUR snapshot; it does not parse a local
PKGBUILD/.SRCINFO.

## Layout
- `src/aur_unsat/core.py` — libalpm vercmp + relation satisfiability
  (shared by CLI and analysis).
- `src/aur_unsat/universe.py` — provider-universe loading (shared by
  CLI and analysis, so they cannot drift).
- `scripts/analyze.py` — census; writes `results/summary.json`
  (single source for all reported numbers) and
  `data/records.jsonl.gz`. `scripts/fetch.py` — snapshot
  sources/hashes (incl. testing repos) over the shared loader.
- `SPEC_FREEZE.md` — definitions frozen after pilot, before census.
- `RESULTS_SUMMARY.md`, `NOVELTY_REVIEW.md`, `paper/paper.pdf`.
- `results/manual_audit.json` — 60 per-case audit notes.

## Non-claims
Declared-dependency resolvability against official+AUR only.
Unofficial repositories, other architectures, and build/runtime
failures for other reasons are out of scope.

MIT licence.
