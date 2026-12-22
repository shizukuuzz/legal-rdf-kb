# -*- coding: utf-8 -*-
"""Bandingkan anotasi batas (anotasi_batas.csv, dibuat dari gambar PDF) dengan unit parser.

Untuk setiap unit beranotasi dicari unit parser dengan jenis dan label yang sama
(dan induk yang sama bila induk dianotasi) yang teksnya diawali kata-kata 'awal'.
  cocok           : unit ada, label benar, awal teks benar
  awal_beda       : unit dengan label itu ada, tetapi awal teksnya lain (batas awal bergeser)
  tidak_ada       : tidak ada unit dengan label itu
Batas akhir: teks milik unit (tanpa anak) tidak boleh memuat awal unit berikutnya di halaman
yang sama ('menelan_berikut').
Baris 'lanjutan': teks awal halaman harus berada di unit pemiliknya, bukan di unit berikutnya.
"""
import csv
import json
import re
import sys
from pathlib import Path

DIR = Path(__file__).resolve().parent
AKAR = DIR.parents[1]
JSON_DIR = AKAR / '02_ekstraksi' / 'hasil' / '20261213_154926' / 'json'

JENIS = {
    'pasal': {'Pasal'}, 'ayat': {'Ayat'}, 'rincian': {'Rincian'}, 'bab': {'Bab'},
    'bagian': {'Bagian'}, 'butir_konsiderans': {'ButirKonsiderans'},
    'butir_dasar_hukum': {'ButirDasarHukum'}, 'pj_umum': {'PenjelasanUmum'},
    'pj_pasal': {'PenjelasanPasal'}, 'pj_unit': {'PenjelasanUnit', 'Rincian'},
}


def tok(s):
    return re.findall(r'\w+', (s or '').lower())


def nlabel(s):
    return ' '.join(tok(s))


def doc_id(berkas):
    return re.sub(r'_(batang_tubuh|penjelasan)$', '', berkas)


def kumpul(d):
    """Daftar (node, rantai label leluhur) untuk semua node."""
    out = []

    def jalan(n, leluhur):
        out.append((n, leluhur))
        lab = nlabel(n.get('label') or '')
        for a in n.get('anak', []):
            jalan(a, leluhur + [lab])

    for z in ['pembukaan', 'batang', 'penutup', 'penjelasan', 'lampiran']:
        x = d.get(z)
        if isinstance(x, dict):
            jalan(x, [])
        elif isinstance(x, list):
            for y in x:
                jalan(y, [])
    return out


def teks_sendiri(n):
    return ' '.join((n.get('teks') or []) + (n.get('teks_penutup') or []))


def label_cocok(jenis, ann_label, n):
    a = nlabel(ann_label)
    lab = nlabel(n.get('label') or '')
    if jenis == 'pj_umum':
        lab = re.sub(r'^[ivxlc]+ ', '', lab)
    if jenis in ('bab', 'bagian'):
        return lab == a or lab.startswith(a + ' ')
    if jenis in ('ayat', 'rincian', 'butir_konsiderans', 'butir_dasar_hukum'):
        return lab == a or nlabel(n.get('nomor') or '') == a
    return lab == a


def awal_cocok(jenis, awal, n):
    t = tok(awal)
    if not t:
        return True
    isi = n.get('judul') if jenis in ('bab', 'bagian') else teks_sendiri(n)
    return tok(isi)[:len(t)] == t


def induk_cocok(induk, leluhur):
    return not induk or nlabel(induk) in leluhur


def mengandung(hay, needle):
    h, n = tok(hay), tok(needle)
    if not n:
        return False
    return any(h[i:i + len(n)] == n for i in range(len(h) - len(n) + 1))


def main():
    ann = list(csv.DictReader(open(DIR / 'anotasi_batas.csv', encoding='utf-8')))
    # koreksi hasil adjudikasi dicatat terpisah; anotasi beku tidak diubah
    kor = {}
    p_kor = DIR / 'koreksi_anotasi.csv'
    if p_kor.exists():
        for k in csv.DictReader(open(p_kor, encoding='utf-8')):
            kor.setdefault(k['no'], []).append(k)
    for r in ann:
        r['koreksi'] = ''
        for k in kor.get(r['no'], []):
            assert r[k['kolom']] == k['nilai_lama'], k
            r[k['kolom']] = k['nilai_baru']
            r['koreksi'] = (r['koreksi'] + '; ' if r['koreksi'] else '') + \
                f"{k['kolom']}: {k['nilai_lama']} -> {k['nilai_baru']}"
    cache = {}
    hasil = []
    for r in ann:
        did = doc_id(r['berkas'])
        if did not in cache:
            cache[did] = kumpul(json.load(open(JSON_DIR / f'{did}.json', encoding='utf-8')))
        nodes = cache[did]
        hal = int(r['halaman'])
        rec = dict(r)
        if r['jenis'] == 'lanjutan':
            pemilik = [n for n, _ in nodes if mengandung(teks_sendiri(n), r['awal'])]
            rec['status'] = 'cocok' if pemilik and (not r['label'] or any(
                label_cocok('rincian', r['label'], n) for n in pemilik)) else 'salah_tempat'
            rec['label_parser'] = '; '.join(f"{n['jenis']} {n.get('label')}" for n in pemilik)
            rec['halaman_parser'] = '; '.join(str(n.get('halaman')) for n in pemilik)
            hasil.append(rec)
            continue
        jen = JENIS[r['jenis']]
        kand = [(n, l) for n, l in nodes if n['jenis'] in jen and label_cocok(r['jenis'], r['label'], n)
                and induk_cocok(r['induk'], l)]
        penuh = [(n, l) for n, l in kand if awal_cocok(r['jenis'], r['awal'], n)]
        pilih = penuh or kand
        if pilih:
            sama_hal = [p for p in pilih if p[0].get('halaman') == hal]
            n, l = (sama_hal or pilih)[0]
            rec['status'] = 'cocok' if penuh else 'awal_beda'
            rec['label_parser'] = f"{n['jenis']} {n.get('label')}"
            rec['halaman_parser'] = n.get('halaman')
            rec['awal_parser'] = ' '.join(tok(n.get('judul') if r['jenis'] in ('bab', 'bagian')
                                             else teks_sendiri(n))[:8])
            rec['_node'] = n
        else:
            rec['status'] = 'tidak_ada'
        hasil.append(rec)

    # batas akhir: teks milik unit tidak boleh memuat label + awal unit berikutnya di halaman
    # yang sama, dan unit berikutnya harus ditemukan sebagai unit tersendiri
    for i, rec in enumerate(hasil):
        n = rec.get('_node')
        if n is None:
            rec['batas_akhir'] = ''
            continue
        rec['batas_akhir'] = 'ok'
        sendiri = teks_sendiri(n)
        for nxt in hasil[i + 1:i + 2]:
            if nxt['berkas'] != rec['berkas'] or nxt['halaman'] != rec['halaman']:
                break
            jarum = nlabel(nxt['label']) + ' ' + ' '.join(tok(nxt['awal']))
            if tok(nxt['awal']) and mengandung(sendiri, jarum):
                rec['batas_akhir'] = f"menelan no {nxt['no']}"
            elif nxt.get('_node') is n:
                rec['batas_akhir'] = f"digabung dengan no {nxt['no']}"

    kolom = ['no', 'berkas', 'halaman', 'urut', 'jenis', 'label', 'awal', 'induk', 'status',
             'batas_akhir', 'label_parser', 'halaman_parser', 'awal_parser', 'koreksi']
    with open(DIR / 'hasil_batas.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=kolom, extrasaction='ignore')
        w.writeheader()
        w.writerows(hasil)

    from collections import Counter
    unit = [h for h in hasil if h['jenis'] != 'lanjutan']
    ring = {
        'halaman': len({(h['berkas'], h['halaman']) for h in hasil}),
        'dokumen': len({doc_id(h['berkas']) for h in hasil}),
        'unit_beranotasi': len(unit),
        'status': dict(Counter(h['status'] for h in unit)),
        'batas_akhir_salah': sum(1 for h in unit if h['batas_akhir'] not in ('ok', '')),
        'dikoreksi_adjudikasi': {h['no']: h['koreksi'] for h in hasil if h['koreksi']},
        'per_jenis': {j: dict(Counter(h['status'] for h in unit if h['jenis'] == j))
                      for j in sorted({h['jenis'] for h in unit})},
        'halaman_sama': sum(1 for h in unit if str(h.get('halaman_parser')) == h['halaman']),
        'lanjutan': {h['no']: (h['status'], h['label_parser']) for h in hasil if h['jenis'] == 'lanjutan'},
        'bukan_cocok': [{k: h.get(k) for k in kolom} for h in hasil
                        if h['status'] != 'cocok' or h['batas_akhir'] not in ('ok', '')],
    }
    json.dump(ring, open(DIR / 'hasil_ringkas.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(ring, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    sys.exit(main())
