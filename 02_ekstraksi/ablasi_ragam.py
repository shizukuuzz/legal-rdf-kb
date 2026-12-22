"""Uji ablasi dua himpunan aturan: aturan umum (Lampiran II UU 12/2011) dan aturan ragam lama (L1-L9).

Menjalankan ekstraksi tiga kali ke satu folder run:
  A. mati          : aturan umum saja
  B. semua         : aturan umum + ragam lama untuk semua dokumen
  C. sebelum_uu12  : ragam lama hanya untuk dokumen yang diundangkan sebelum 12 Agustus 2011
lalu membandingkan himpunan triple (selisih per kategori informasi dan per era dokumen) serta pemakaian tiap aturan.
Tidak memakai GT: yang dibandingkan adalah keluaran antarmode.
"""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rdflib import Graph  # noqa: E402

from konfigurasi import HASIL_EKSTRAKSI, NS_DATA, cap_waktu  # noqa: E402
import ekstrak_rdf  # noqa: E402

MODE = [('A_mati', 'mati'), ('B_semua', 'semua')]


def baca_csv(p):
    return list(csv.DictReader(open(p, encoding='utf-8')))


def main(folder=None):
    akar = Path(folder) if folder else HASIL_EKSTRAKSI / f'{cap_waktu()}_ablasi_ragam'
    akar.mkdir(parents=True, exist_ok=False)
    graf, info = {}, {}
    for nama, mode in MODE:
        run = ekstrak_rdf.main(akar / nama, mode)
        g = Graph()
        g.parse(run / 'gabungan.nt', format='nt')
        graf[nama] = g
        info[nama] = {'run': run, 'dok': baca_csv(run / 'log' / 'dokumen.csv'), 'era': baca_csv(run / 'log' / 'era_dokumen.csv'),
                      'relasi': baca_csv(run / 'log' / 'relasi.csv'), 'rujukan': baca_csv(run / 'log' / 'rujukan.csv')}
    # peta IRI dokumen -> era (dari mode B)
    era_id = {r['dokumen']: r['era'] for r in info['B_semua']['era']}
    iri_era = {r['iri']: era_id[r['dokumen']] for r in info['B_semua']['dok']}
    korpus_iri = set(iri_era)

    def era_subjek(s):
        dok = NS_DATA + str(s)[len(NS_DATA):].split('/')[0]
        return iri_era.get(dok, 'peraturan dirujuk (luar korpus)')

    def kat(t):
        return ekstrak_rdf.kategori(t[0], t[1], t[2], set(), korpus_iri)

    keluar = []

    def tulis(s=''):
        print(s)
        keluar.append(s)

    tulis('# Uji ablasi aturan ragam lama')
    tulis()
    tulis('| Mode | Triple gabungan | Rujukan unit (dalam/antar/luar/tak) | mencabut | mengubah | mulai berlaku | berdasarkan |')
    tulis('|---|---|---|---|---|---|---|')
    for nama, _ in MODE:
        i = info[nama]
        st = Counter(r['status'] for r in i['rujukan'])
        rl = Counter(r['relasi'] for r in i['relasi'])
        tulis(f"| {nama} | {len(graf[nama])} | {st['dalam']}/{st['antar']}/{st['luar']}/{st['tak_terselesaikan']} | "
              f"{rl['mencabut']} | {rl['mengubah']} | {rl['mulaiBerlaku']} | {rl['berdasarkan']} |")
    tulis()
    for x, y in (('B_semua', 'A_mati'),):
        hilang = graf[x] - graf[y]
        tambah = graf[y] - graf[x]
        tulis(f'## {x} dibanding {y}')
        tulis(f'- triple hanya di {x}: {len(hilang)}; triple hanya di {y}: {len(tambah)}')
        tab = defaultdict(Counter)
        for t in hilang:
            tab[era_subjek(t[0])][kat(t)] += 1
        for e, c in sorted(tab.items()):
            tulis(f'- hanya di {x}, {e}: ' + ', '.join(f'{k} {v}' for k, v in c.most_common()))
        tab2 = defaultdict(Counter)
        for t in tambah:
            tab2[era_subjek(t[0])][kat(t)] += 1
        for e, c in sorted(tab2.items()):
            tulis(f'- hanya di {y}, {e}: ' + ', '.join(f'{k} {v}' for k, v in c.most_common()))
        rx = {(r['relasi'], r['dokumen'], r['peraturan']) for r in info[x]['relasi'] if r['relasi'] != 'berdasarkan'}
        ry = {(r['relasi'], r['dokumen'], r['peraturan']) for r in info[y]['relasi'] if r['relasi'] != 'berdasarkan'}
        for r in sorted(rx - ry):
            tulis(f'  - relasi hanya di {x}: {r[0]} {r[1]} -> {r[2].rsplit("/", 1)[-1]} ({era_id.get(r[1])})')
        for r in sorted(ry - rx):
            tulis(f'  - relasi hanya di {y}: {r[0]} {r[1]} -> {r[2].rsplit("/", 1)[-1]} ({era_id.get(r[1])})')
        tulis()
    tulis('## Pemakaian aturan ragam lama (mode B)')
    tulis('| Kode | Bentuk | Pemakaian | Dokumen | sebelum UU 12/2011 | sesudah UU 12/2011 | Dokumen sesudah UU 12/2011 |')
    tulis('|---|---|---|---|---|---|---|')
    for r in baca_csv(info['B_semua']['run'] / 'log' / 'aturan_ragam_lama.csv'):
        sesudah = [d for d in r['daftar_dokumen'].split() if era_id.get(d) == 'sesudah UU 12/2011']
        tulis(f"| {r['kode']} | {r['uraian']} | {r['jumlah_pemakaian']} | {r['dokumen']} | {r['dokumen_sebelum_uu12']} | "
              f"{r['dokumen_sesudah_uu12']} | {' '.join(sesudah)} |")
    era_n = Counter(era_id.values())
    tulis()
    tulis(f"Dokumen per era: {dict(era_n)}")
    (akar / 'ablasi_ragam_lama.md').write_text('\n'.join(keluar) + '\n', encoding='utf-8')
    return akar


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
