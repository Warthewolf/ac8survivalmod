"""sigscan.py : every signature in runtime/sigs.h checked against AceCombat8.exe (run it after each game update).

  python -I tools/re/sigscan.py [<exe>]          (default: $AC8_DIR/Game/Binaries/Win64/AceCombat8.exe)

A sig `kSigX` with a mask `kSigXMask` (0 = wildcard) is scanned in the executable sections. Each must match exactly
once (the runtime drops a pattern found 0 or 2+ times). Prints one line per sig: OK / MISSING / MULTIPLE, its count
and the first match's VA, then a summary; exit 1 when any sig is not found exactly once.
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from exe import Exe, default_exe  # noqa: E402

SIGS = os.path.join(HERE, '..', '..', 'runtime', 'sigs.h')
ARRAY = re.compile(r'static\s+const\s+uint8_t\s+(\w+)\s*\[\s*(\d+)\s*\]\s*=\s*\{([^}]*)\}', re.S)


def load_sigs(path=SIGS):
    """{name: (bytes, mask or None)} for every kSig array that isn't itself a mask."""
    arrays = {}
    for name, n, body in ARRAY.findall(open(path, encoding='utf-8').read()):
        body = re.sub(r'/\*.*?\*/', '', body, flags=re.S)
        vals = [int(t, 0) for t in re.findall(r'0x[0-9A-Fa-f]+|\d+', body)]
        if len(vals) != int(n):
            print('warning: %s has %d values for [%s]' % (name, len(vals), n))
        arrays[name] = bytes(vals)
    sigs = {}
    for name, b in arrays.items():
        if name.endswith('Mask'):
            continue
        sigs[name] = (b, arrays.get(name + 'Mask'))
    return sigs


def regex_for(b, mask):
    return re.compile(b''.join(b'.' if (mask and not mask[i]) else re.escape(b[i:i + 1]) for i in range(len(b))), re.S)


def main():
    x = Exe(sys.argv[1] if len(sys.argv) > 1 else default_exe())
    sigs = load_sigs()
    d = x.d
    ranges = [(ra, ra + rs) for name, sva, vs, ra, rs, ch in x.code_sections()]
    bad = 0
    for name, (b, mask) in sigs.items():
        rx = regex_for(b, mask)
        hits = []
        for lo, hi in ranges:
            for m in rx.finditer(d, lo, hi):
                hits.append(m.start())
                if len(hits) > 5:
                    break
        state = 'OK' if len(hits) == 1 else ('MISSING' if not hits else 'MULTIPLE')
        if state != 'OK':
            bad += 1
        va = hex(x.va(hits[0])) if hits else '-'
        print('%-8s %-28s n=%d  %s%s' % (state, name, len(hits), va, '' if mask is None else '  (masked)'))
    print('%d sigs, %d OK, %d not found exactly once' % (len(sigs), len(sigs) - bad, bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
