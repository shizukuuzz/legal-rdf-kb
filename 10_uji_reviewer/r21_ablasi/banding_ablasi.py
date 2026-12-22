# -*- coding: utf-8 -*-
"""Compare per-question and per-item scores of configuration A (legacy-style rules off) and B (all rules on),
both scored against the same key.

    python 10_uji_reviewer/r21_ablasi/banding_ablasi.py <scores_A> <scores_B> <output.json>

hasil_banding.json in this folder holds the per-CQ counts for the 50 regulations of the manuscript; its list of
changed questions is limited to the sample regulations in this repository."""
import csv, json, collections, sys
from pathlib import Path
csv.field_size_limit(10**9)


def load(p):
    return {(r['cq'], r['id_peraturan'], r['pertanyaan']): r
            for r in csv.DictReader(open(Path(p) / 'rincian_cq.csv', encoding='utf-8'))}


def main(a_dir, b_dir, out):
    A, B = load(a_dir), load(b_dir)
    assert A.keys() == B.keys()
    tot = collections.defaultdict(collections.Counter)
    baris = []
    for k in A:
        a, b = A[k], B[k]
        if (a['f1'], a['lebih'], a['kurang']) == (b['f1'], b['lebih'], b['kurang']):
            continue
        s = lambda x: set(map(str, json.loads(x)))
        la, lb, ka, kb = s(a['lebih']), s(b['lebih']), s(a['kurang']), s(b['kurang'])
        t = tot[k[0]]
        t['pertanyaan_berubah'] += 1
        t['f1_naik'] += float(b['f1']) > float(a['f1'])
        t['f1_turun'] += float(b['f1']) < float(a['f1'])
        t['butir_benar_tambah'] += len(ka - kb)
        t['butir_benar_hilang'] += len(kb - ka)
        t['butir_salah_baru'] += len(lb - la)
        t['butir_salah_hilang'] += len(la - lb)
        baris.append({'cq': k[0], 'id_peraturan': k[1], 'pertanyaan': k[2], 'f1_A': a['f1'], 'f1_B': b['f1'],
                      'benar_tambah': sorted(ka - kb), 'benar_hilang': sorted(kb - ka),
                      'salah_baru': sorted(lb - la), 'salah_hilang': sorted(la - lb)})
    out = Path(out)
    if out.exists():
        sys.exit(f'output exists: {out}')
    json.dump({'per_cq': {c: dict(v) for c, v in sorted(tot.items())}, 'rincian': baris},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for c, v in sorted(tot.items()):
        print(c, dict(v))


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
