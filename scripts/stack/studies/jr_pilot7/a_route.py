"""JR pilot 7 branch A, DS-333 (brief addendum 1): run scripts/pcbgen/route.py unchanged, with one step inserted from
outside: after route_kicad.py prepare has exported routing-work/input.dsn and before the router starts, a_dsnfilter.py
removes the 176 neck-down keep-out entries from that DSN (the board keeps its areas).

route.py is imported as a module and run through its own main(); only its module-level run() helper is wrapped so the
filter runs right after the prepare command returns. Nothing else is touched: router image, flags, heap, threads,
limits, prepared DRC, import (route_kicad.py finish) and post DRC are route.py's own. A filter STOP raises inside
route.py's pipeline, so the router never starts and route.py reports PIPELINE FAILED.
Usage (repository root, under scripts/pcbgen/with_route_guard.sh like route.sh): python3 a_route.py <route.py arguments>
Unvalidated draft tooling.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
import scripts.pcbgen.route as route  # noqa: E402

FILTER = Path(__file__).resolve().parent / 'a_dsnfilter.py'
_run = route.run


def run(command, log=None, check=True):
    done = _run(command, log=log, check=check)
    if 'scripts/pcbgen/route_kicad.py' in command and 'prepare' in command and '--dsn' in command:
        dsn = ROOT / command[command.index('--dsn') + 1]
        board = ROOT / command[command.index('--board') + 1]
        f = subprocess.run([sys.executable, str(FILTER), str(dsn), str(board), str(dsn.with_name('input-unfiltered.dsn')),
                            str(dsn.with_name('dsn-filter.json'))], cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        print(f.stdout, end='')
        if f.returncode:
            raise RuntimeError('DS-333 neck-down DSN filter STOP (see routing-work/dsn-filter.json)')
    return done


route.run = run
if __name__ == '__main__':
    raise SystemExit(route.main())
