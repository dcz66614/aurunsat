"""aur-unsat CLI: check whether one AUR package's declared hard
dependencies resolve against the official+AUR universe.

Exit codes: 0 resolved / no hard deps, 1 strict (unsatisfied hard dep),
2 indeterminate, not found, or fetch error.

By default it downloads the AUR metadata archive and official repo
databases into a cache directory (AUR_UNSAT_CACHE or ~/.cache/aur-unsat)
and reuses them for 6 hours.  --data-dir points at a directory already
containing aur-meta-ext.json.gz and core/extra/multilib.db.tar.gz
(the frozen snapshot layout used by the paper).  Universe loading is
aur_unsat.universe, shared with the census analysis.  Note the CLI
checks packages already published in the AUR snapshot; it does not
parse a local PKGBUILD/.SRCINFO.
"""
import argparse
import json
import os
import sys
import time
import urllib.request

from aur_unsat.core import classify_package
from aur_unsat.universe import load_universe

UA = 'aur-unsat/0.1'
URLS = {
    'aur-meta-ext.json.gz':
        'https://aur.archlinux.org/packages-meta-ext-v1.json.gz',
    'core.db.tar.gz':
        'https://geo.mirror.pkgbuild.com/core/os/x86_64/core.db.tar.gz',
    'extra.db.tar.gz':
        'https://geo.mirror.pkgbuild.com/extra/os/x86_64/extra.db.tar.gz',
    'multilib.db.tar.gz':
        'https://geo.mirror.pkgbuild.com/multilib/os/x86_64/multilib.db.tar.gz',
}


def _ensure_data(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    for fn, url in URLS.items():
        path = os.path.join(data_dir, fn)
        if os.path.exists(path) and time.time() - os.path.getmtime(path) < 6 * 3600:
            continue
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=120) as resp, \
                open(path + '.tmp', 'wb') as f:
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
        os.replace(path + '.tmp', path)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='aur-unsat')
    ap.add_argument('package')
    ap.add_argument('--data-dir', default=os.environ.get(
        'AUR_UNSAT_CACHE',
        os.path.expanduser('~/.cache/aur-unsat')))
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--no-fetch', action='store_true',
                    help='use data-dir as-is (frozen snapshot)')
    args = ap.parse_args(argv)
    try:
        if not args.no_fetch:
            _ensure_data(args.data_dir)
        aur, providers = load_universe(args.data_dir)
    except Exception as exc:  # fetch/parse failure is indeterminate
        print(f'aur-unsat: cannot load universe: {exc}', file=sys.stderr)
        return 2
    pkg = next((p for p in aur if p['Name'] == args.package), None)
    if pkg is None:
        print(f'aur-unsat: {args.package} not in AUR snapshot',
              file=sys.stderr)
        return 2
    result = classify_package(pkg, providers)
    if args.json:
        print(json.dumps({'package': args.package,
                          'version': pkg['Version'],
                          'maintainer': pkg.get('Maintainer'),
                          'class': result['class'],
                          'unsatisfied': result['unsatisfied'],
                          'malformed': result['malformed']}, indent=1))
    else:
        print(f"{args.package} {pkg['Version']}: {result['class']}")
        for u in result['unsatisfied']:
            print(f"  unsatisfied ({u['field']}): {u['relation']} "
                  f"[{u['status']}]")
        for m in result['malformed']:
            print(f"  malformed ({m['field']}): {m['relation']}")
    return {'strict': 1, 'resolved': 0, 'no_hard_deps': 0,
            'indeterminate': 2}[result['class']]


if __name__ == '__main__':
    sys.exit(main())
