"""Core logic for AurUnsat: pacman (libalpm) version comparison and
dependency relation satisfiability against a provider universe.

A provider universe maps a provided name to a list of
(provider_package, provided_version_or_None, source) entries, where
source is 'official', 'aur' or 'group'.  Following pacman semantics, an
unversioned provide does not satisfy a versioned dependency.

vercmp() is a faithful reimplementation of libalpm's
alpm_pkg_vercmp()/rpmvercmp() (lib/libalpm/version.c): versions parse
as [epoch:]version[-release] (epoch only when the string starts with
digits followed by ':'; release is after the last '-'; a missing
release equals any release), and each field is compared segment by
segment where a segment is a run of separator (non-alphanumeric)
characters followed by an alphabetic or numeric body.  Separator
counts matter when both segments have bodies (more separators sorts
newer); a trailing separator-led segment sorts after no segment
(1.0 < 1.0.a, 1.0 < 1.0~rc1 -- '~' is an ordinary separator in
libalpm, not a Debian pre-release marker), while a trailing bare
alphabetic segment sorts before no segment (1.0a < 1.0).
"""
import re

_REL_RE = re.compile(r'^\s*([A-Za-z0-9@._+\-]+)\s*(>=|<=|=|>|<)?\s*([^<>=]*?)\s*$')


def _is_alnum(c):
    return c.isascii() and c.isalnum()


def _rpmvercmp(a, b):
    """libalpm rpmvercmp() on one field (epoch/version/release)."""
    if a == b:
        return 0
    i = j = 0
    la, lb = len(a), len(b)
    while i < la and j < lb:
        si = i
        while i < la and not _is_alnum(a[i]):
            i += 1
        sj = j
        while j < lb and not _is_alnum(b[j]):
            j += 1
        if i >= la or j >= lb:
            # dangling segment on at least one side: separators are
            # ignored; alpha body < none < numeric body
            if i >= la and j >= lb:
                return 0
            if i >= la:
                return 1 if b[j].isalpha() else -1
            return -1 if a[i].isalpha() else 1
        if (i - si) != (j - sj):
            return 1 if (i - si) > (j - sj) else -1
        ei = i
        if a[i].isdigit():
            while ei < la and a[ei].isdigit():
                ei += 1
            a_num = True
        else:
            while ei < la and a[ei].isalpha():
                ei += 1
            a_num = False
        ej = j
        if b[j].isdigit():
            while ej < lb and b[ej].isdigit():
                ej += 1
            b_num = True
        else:
            while ej < lb and b[ej].isalpha():
                ej += 1
            b_num = False
        if a_num != b_num:
            return 1 if a_num else -1
        sa, sb = a[i:ei], b[j:ej]
        if a_num:
            na, nb = sa.lstrip('0'), sb.lstrip('0')
            if len(na) != len(nb):
                return 1 if len(na) > len(nb) else -1
            if na != nb:
                return 1 if na > nb else -1
        elif sa != sb:
            return 1 if sa > sb else -1
        i, j = ei, ej
    if i >= la and j >= lb:
        return 0
    # one side exhausted: separator-led (incl. dangling) and numeric
    # remaining segments sort after none; bare alpha sorts before none
    if i < la:
        return -1 if a[i].isalpha() else 1
    return 1 if b[j].isalpha() else -1


def _parse_evr(evr):
    """libalpm parseEVR(): [epoch:]version[-release].  Epoch counts
    only when the string begins with digits followed by ':'."""
    epoch = '0'
    rest = evr
    k = 0
    while k < len(evr) and evr[k].isdigit():
        k += 1
    if k > 0 and k < len(evr) and evr[k] == ':':
        epoch, rest = evr[:k], evr[k + 1:]
    ver, sep, rel = rest.rpartition('-')
    if not sep:
        ver, rel = rest, None
    return epoch, ver, rel


def vercmp(a, b):
    """pacman/libalpm version comparison. Returns -1, 0 or 1."""
    if a == b:
        return 0
    ea, va, ra = _parse_evr(a)
    eb, vb, rb = _parse_evr(b)
    c = _rpmvercmp(ea, eb)
    if c:
        return c
    c = _rpmvercmp(va, vb)
    if c:
        return c
    if ra is not None and rb is not None:
        return _rpmvercmp(ra, rb)
    return 0


def parse_relation(text):
    """Parse 'name', 'name>=1.0', 'libfoo.so=1-64' etc.
    Returns (name, op_or_None, version_or_None) or None if malformed.
    A trailing comma is malformed (not silently stripped)."""
    if not isinstance(text, str):
        return None
    t = text.strip()
    if not t:
        return None
    m = _REL_RE.match(t)
    if not m:
        return None
    name, op, ver = m.group(1), m.group(2), m.group(3).strip()
    if op and not ver:
        return None
    if not op and ver:
        return None
    if ver and (',' in ver or ' ' in ver or '$' in ver):
        return None
    return name, op, (ver or None)


def parse_provide(text):
    """Parse a Provides entry: only 'name' or 'name=version' are legal
    in pacman; any other operator is malformed and provides nothing."""
    parsed = parse_relation(text)
    if parsed is None:
        return None
    name, op, ver = parsed
    if op not in (None, '='):
        return None
    return name, ver


def _satisfies(provided_version, op, wanted):
    if op is None:
        return True
    if provided_version is None:
        return False  # pacman: unversioned provide != versioned dep
    c = vercmp(provided_version, wanted)
    return {'=': c == 0, '>=': c >= 0, '<=': c <= 0,
            '>': c > 0, '<': c < 0}[op]


def check_relation(text, providers):
    """providers: dict name -> list of (pkg, version_or_None, source).
    Returns dict with status in
    satisfied / unsatisfied_missing / unsatisfied_version / malformed,
    plus the satisfying provider (if any) and candidate versions seen."""
    parsed = parse_relation(text)
    if parsed is None:
        return {'relation': text, 'status': 'malformed'}
    name, op, ver = parsed
    cands = providers.get(name, [])
    for pkg, pver, source in cands:
        if _satisfies(pver, op, ver):
            return {'relation': text, 'status': 'satisfied',
                    'provider': pkg, 'provider_version': pver,
                    'source': source}
    if not cands:
        return {'relation': text, 'status': 'unsatisfied_missing',
                'name': name}
    return {'relation': text, 'status': 'unsatisfied_version',
            'name': name,
            'candidate_versions': sorted({str(v) for _, v, _ in cands})[:8]}


def classify_package(pkg, providers, dep_fields=('Depends', 'MakeDepends')):
    """Classify one AUR package dict against the provider universe.
    strict: >=1 hard dep unsatisfied (missing or version).
    indeterminate: no unsatisfied dep but >=1 malformed relation.
    resolved: every hard dep satisfied.  no_hard_deps: none declared."""
    checks = []
    for field in dep_fields:
        for rel in pkg.get(field) or []:
            r = check_relation(rel, providers)
            r['field'] = field
            checks.append(r)
    unsat = [c for c in checks if c['status'].startswith('unsatisfied')]
    malformed = [c for c in checks if c['status'] == 'malformed']
    if not checks:
        cls = 'no_hard_deps'
    elif unsat:
        cls = 'strict'
    elif malformed:
        cls = 'indeterminate'
    else:
        cls = 'resolved'
    return {'name': pkg['Name'], 'class': cls, 'checks': checks,
            'unsatisfied': unsat, 'malformed': malformed}
