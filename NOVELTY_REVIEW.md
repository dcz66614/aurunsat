# Novelty review — AurUnsat (2026-12-25)

Targeted search only; absence of a prior census is a search result,
not proof of absence. Queries run 2026-12-25: "AUR packages broken
dependencies unsatisfiable audit", "\"AUR\" packages \"unsatisfied
dependencies\" statistics", "aurutils aur-depends dependency
resolution".

## Near neighbours found
- **aurutils** (Alad Wenter; https://github.com/aurutils/aurutils):
  per-package dependency resolution/graph validation for building
  (aur-depends, aur-graph). It answers "what does this package need",
  not "what share of maintained AUR packages cannot resolve at all".
  No published census rate found.
- **AUR Report Card / pkglint** (https://jamison.lahman.dev/pkglint/,
  scanned 2026-12-24): static PKGBUILD hygiene grading of 54,733
  packages. Hygiene findings, not dependency satisfiability against
  the official+AUR universe.
- **alpm SRCINFO test-vector issue**
  (https://gitlab.archlinux.org/archlinux/alpm/alpm/-/work_items/158):
  ~1,500 SRCINFO parse errors over ~94,000 AUR packages, categorised.
  Parse validity, not satisfiability; our malformed-relation count
  (73 relations / 49 eligible packages) is consistent in spirit but
  a different quantity.
- **Forum/press discussion** of AUR breakage and orphan cleanup
  (e.g. https://bbs.archlinux.org/viewtopic.php?pid=2101379): asserts
  thousands of stale packages probably cannot build, explicitly
  "without proof" / no conclusive test. Anecdotal, no measurement.
- **Satyrus-manjaro** (https://github.com/doug445/Satyrus-manjaro/):
  Manjaro-lag wrappers detecting AUR packages broken by library
  bumps on one system. Different universe (Manjaro), no AUR-wide rate.

## Differentiation
Full census (not sample) of maintained AUR packages against the
joint official+AUR provider universe with pacman relation semantics
(versioned/unversioned provides, groups, vercmp), anti-inflation
denominator (orphans excluded from headline), decomposition by
missing vs version, field, recency, maintainer and dep-name
structure, pre-registered sensitivities, and a shipped CLI
using the same core. The honest finding is that the rate is small
(0.81%); the contribution is the measurement and its diffuse
long-tail structure with family clusters, not a claim of widespread breakage.
