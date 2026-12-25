# P095 AurUnsat — SPEC FREEZE (2026-12-25, before census)

Replacement topic for P095 after HacsClash pilot NO-GO (eligible 49,
conflict 1, active positives 0; archived in `~/workspace/p095-establishment/`).
Topic proposed by Gemini ideation (partial reply, generation stalled;
conversation https://gemini.google.com/app/53177263081fdabe). All numbers
below were independently measured; Gemini's figures were not reused.

## Question
Among *maintained* Arch User Repository (AUR) packages, how many declare
a hard dependency (`Depends` or `MakeDepends`) that cannot be satisfied
by any package in the official Arch repositories (core/extra/multilib,
x86_64) or in the AUR itself — i.e. the package cannot even resolve its
declared dependencies before building?

## Pilot (run before this freeze)
Random sample of 3,000 maintained AUR packages (seed 9502) against the
snapshot below: 2,727 with hard deps, 25 strict (0.92%), spanning many
maintainers and every LastModified year bucket 2023–2026 (2026: 11/1,462
= 0.75%). Gate (strict >= 8, multiple maintainers, active positives
present, eligible denominator large): **PASS**. No gate was relaxed;
the pilot is disclosed here and in the paper.

## Frozen definitions
- Snapshot: AUR `packages-meta-ext-v1.json.gz` + official
  core/extra/multilib `*.db.tar.gz` (geo.mirror.pkgbuild.com), fetched
  2026-12-25; SHA-256 in summary.json. Testing repos fetched the same
  day for one sensitivity only.
- Provider universe: every official package (own name at its Version,
  plus Provides with declared versions), every AUR package likewise,
  plus official package groups as unversioned providers (e.g.
  base-devel). Pacman semantics: an unversioned provide does not
  satisfy a versioned dependency. Version comparison is pacman
  vercmp (epoch > pkgver > pkgrel; pkgrel compared only if both sides
  carry one).
- Eligible (headline denominator): Maintainer is non-null AND at
  least one hard dependency in Depends/MakeDepends. Orphans are
  excluded from the headline (reported as sensitivity) so stale
  abandonment cannot inflate the rate. CheckDepends and OptDepends
  are excluded (sensitivity adds CheckDepends).
- Strict: >= 1 hard dependency unsatisfied — either no provider of
  that name exists in the universe (`unsatisfied_missing`) or providers
  exist but none satisfies the version relation
  (`unsatisfied_version`). Malformed relations (unparseable) never
  make a package strict; a package with only malformed relations is
  `indeterminate`, reported separately.
- Headline: strict / eligible over the full census (no sampling, so
  no sampling CI; a maintainer-cluster bootstrap interval is reported
  as a descriptive superpopulation interval only).
- Non-claims: this measures declared-dependency resolvability against
  official+AUR only. It does not claim packages fail to build for
  other reasons, does not cover unofficial repos (e.g. chaotic-aur),
  other architectures' official repos, or transitive breakage
  (reported separately as exploratory exposure).

## Pre-registered sensitivities (all must appear in summary.json)
1. Orphans included; orphans only.
2. Recency strata by LastModified year (<=2022, 2023, 2024, 2025, 2026)
   and maintained+modified-2025+ subset.
3. Depends-only and MakeDepends-only strict.
4. Adding CheckDepends to hard deps.
5. Missing-only strict (drop version-only strict).
6. Adding official testing repos to the universe.
7. Excluding out-of-date-flagged packages.
8. Vote-weighted and popularity-weighted strict share.
9. Leave-largest-maintainer-out; one-package-per-maintainer mean.
10. PackageBase level (base strict if any split package strict).
11. Excluding strict cases whose only unsatisfied deps are soname/ABI
    names (contain `.so` or `X-ABI`).
12. Transitive exposure (exploratory): resolved packages that directly
    depend (by exact AUR package name) on a strict AUR package.

## Audit
60 cases (seed 9503): 30 strict, 20 resolved, 10 other classes if
available (else more resolved). Each case read individually against
the provider universe; per-case notes in results/manual_audit.json.
Single annotator (LLM-assisted), disclosed. Audit cases are drawn from
the census after classification; the classifier was not tuned on them
(core logic was frozen at pilot; any bug found in audit is reported,
fixed, and the census re-run, with both numbers disclosed).
