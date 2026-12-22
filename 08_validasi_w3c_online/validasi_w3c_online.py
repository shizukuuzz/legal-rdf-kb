"""Tahap 3b: validasi daring dengan W3C RDF Validator (https://www.w3.org/RDF/Validator/).

Validator W3C memakai parser ARP (Jena) dan hanya menerima RDF/XML. Karena itu setiap berkas Turtle hasil
ekstraksi (dan kosakata) diubah ke RDF/XML dengan rdflib, lalu dikirim ke layanan `rdfval`. Yang dicatat
per berkas: lolos atau tidak, pesan error/peringatan ARP, dan jumlah triple menurut W3C dibandingkan dengan
jumlah triple menurut rdflib.

Sebelum data dinilai, validator diuji dengan dua kontrol: RDF/XML sah (harus lolos) dan RDF/XML rusak
(harus memunculkan error). Satu potongan contoh (satu pasal, argumen --contoh) dikirim dengan mode
PRINT_BOTH agar W3C menggambar grafnya; gambar PNG dan SVG diunduh untuk makalah.

Hanya teks peraturan publik yang dikirim. User-Agent generik, permintaan berurutan dengan jeda.
Keluaran ke folder run baru `08_validasi_w3c_online/hasil/<waktu>/`.

python validasi_w3c_online.py <folder run ekstraksi> [--contoh <IRI subjek awalan> [--persis ...]] [--jeda 5] [--maks-triple 1000] [--hanya-contoh]
"""
import argparse
import csv
import gzip
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rdflib import Graph, URIRef  # noqa: E402

from konfigurasi import KOSAKATA, cap_waktu  # noqa: E402

LAYANAN = 'https://www.w3.org/RDF/Validator/rdfval'
DASAR_GAMBAR = 'https://www.w3.org/RDF/Validator/'
AGEN = 'rdf-validation-client/1.0'
HASIL = Path(__file__).resolve().parent / 'hasil'

RX_SUKSES = re.compile(r'Your RDF document validated successfully', re.I)
RX_ERROR = re.compile(r'Error:\s*(\{E\d+\}[^<]*)')
RX_PERINGATAN = re.compile(r'Warning:\s*(\{W\d+\}[^<]*)')
RX_BARIS_TRIPLE = re.compile(r'<tr><td>(\d+)</td>')
RX_GAMBAR = re.compile(r'href=["\'](ARPServlet\.tmp/[^"\']+\.(png|svg))["\']')

KONTROL_SAH = '''<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:ex="http://example.org/">
<rdf:Description rdf:about="http://example.org/a"><ex:p>x</ex:p></rdf:Description>
</rdf:RDF>'''
KONTROL_RUSAK = KONTROL_SAH.replace('<ex:p>x</ex:p>', '<ex:p rdf:resource="http://example.org/b">x</ex:p>')


def kirim(rdfxml, mode, format_gambar='PNG_LINK'):
    data = urllib.parse.urlencode({'RDF': rdfxml, 'PARSE': 'Parse RDF', 'TRIPLES_AND_GRAPH': mode,
                                   'FORMAT': format_gambar}).encode('utf-8')
    req = urllib.request.Request(LAYANAN, data=data, headers={'User-Agent': AGEN})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=600) as r:
        isi = r.read().decode('utf-8', errors='replace')
        status = r.status
    return status, isi, round(time.time() - t0, 1)


def baca_hasil(isi):
    return {
        'lolos': bool(RX_SUKSES.search(isi)),
        'error': [html.unescape(e).strip() for e in RX_ERROR.findall(isi)],
        'peringatan': [html.unescape(w).strip() for w in RX_PERINGATAN.findall(isi)],
        'triple_w3c': len(RX_BARIS_TRIPLE.findall(isi)),
        'gambar': [g for g, _ in RX_GAMBAR.findall(isi)],
    }


def ke_rdfxml(g):
    return g.serialize(format='xml')


def unduh(url, tujuan):
    req = urllib.request.Request(url, headers={'User-Agent': AGEN})
    with urllib.request.urlopen(req, timeout=120) as r:
        tujuan.write_bytes(r.read())


def simpan_html(folder, nama, isi):
    with gzip.open(folder / f'{nama}.html.gz', 'wt', encoding='utf-8') as f:
        f.write(isi)


def uji_kontrol(keluar, jeda):
    hasil = {}
    for nama, rdf, harus_lolos in (('kontrol_sah', KONTROL_SAH, True), ('kontrol_rusak', KONTROL_RUSAK, False)):
        status, isi, dtk = kirim(rdf, 'PRINT_TRIPLES')
        simpan_html(keluar / 'html', nama, isi)
        b = baca_hasil(isi)
        tertangkap = b['lolos'] if harus_lolos else (not b['lolos'] and len(b['error']) > 0)
        hasil[nama] = {'http': status, 'detik': dtk, 'harapan': 'lolos' if harus_lolos else 'error',
                       'sesuai_harapan': tertangkap, **{k: b[k] for k in ('lolos', 'error', 'triple_w3c')}}
        print(f'  {nama}: lolos={b["lolos"]} error={len(b["error"])} -> sesuai harapan={tertangkap}')
        time.sleep(jeda)
    return hasil


def potong_contoh(berkas_ttl, awalan, persis=None):
    """Subgraf: semua triple yang subjeknya `awalan` atau turunannya; bila `persis` diberikan, hanya subjek itu."""
    g = Graph()
    g.parse(berkas_ttl, format='turtle')
    sub = Graph()
    for pfx, ns in g.namespaces():
        sub.bind(pfx, ns)
    for s, p, o in g:
        if persis is not None:
            if str(s) in persis:
                sub.add((s, p, o))
        elif isinstance(s, URIRef) and (str(s) == awalan or str(s).startswith(awalan + '/')):
            sub.add((s, p, o))
    return sub


def pecah(g, maks):
    """Bagi graf menjadi beberapa graf berisi paling banyak `maks` triple; triple satu subjek tidak dipisah.

    Layanan W3C menolak kiriman besar (HTTP 500), jadi berkas besar dikirim per bagian. Gabungan semua bagian sama
    dengan graf asal, sehingga jumlah triple per bagian dapat dijumlahkan dan dibandingkan.
    """
    if len(g) <= maks:
        return [g]
    bagian, kini = [], None
    for s in sorted(set(g.subjects()), key=str):
        tr = list(g.triples((s, None, None)))
        if kini is None or (len(kini) + len(tr) > maks and len(kini) > 0):
            kini = Graph()
            for pfx, ns in g.namespaces():
                kini.bind(pfx, ns)
            bagian.append(kini)
        for t in tr:
            kini.add(t)
    assert sum(len(b) for b in bagian) == len(g)
    return bagian


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('run_ekstraksi')
    ap.add_argument('--contoh', default=None, help='IRI subjek awalan untuk potongan contoh bergambar')
    ap.add_argument('--persis', nargs='+', default=None,
                    help='akhiran IRI (relatif terhadap --contoh) yang diambil persis, mis. "" ayat-3 ayat-3/rincian-a')
    ap.add_argument('--jeda', type=float, default=5.0)
    ap.add_argument('--hanya-contoh', action='store_true')
    ap.add_argument('--maks-triple', type=int, default=1000, help='batas triple per kiriman (server W3C menolak kiriman besar)')
    a = ap.parse_args()

    run = Path(a.run_ekstraksi)
    keluar = HASIL / cap_waktu()
    for sub in ('html', 'rdfxml', 'gambar'):
        (keluar / sub).mkdir(parents=True, exist_ok=True)
    print(f'run ekstraksi: {run}\nkeluaran   : {keluar}')

    ringkas = {'layanan': LAYANAN, 'parser': 'ARP (W3C RDF Validator)', 'run_ekstraksi': str(run),
               'user_agent': AGEN, 'jeda_detik': a.jeda}

    print('[1] uji kontrol')
    ringkas['uji_kontrol'] = uji_kontrol(keluar, a.jeda)

    if a.contoh:
        print('[2] potongan contoh')
        dok = a.contoh.rstrip('/').split('/data/')[1].split('/')[0]
        dasar = a.contoh.rstrip('/')
        persis = None if a.persis is None else {dasar + ('/' + x if x else '') for x in a.persis}
        sub = potong_contoh(run / 'ttl' / f'{dok}.ttl', dasar, persis)
        rdfxml = ke_rdfxml(sub)
        (keluar / 'rdfxml' / 'contoh.rdf').write_text(rdfxml, encoding='utf-8')
        (keluar / 'contoh.ttl').write_text(sub.serialize(format='turtle'), encoding='utf-8')
        info = {'awalan': a.contoh, 'persis': sorted(persis) if persis else None, 'triple_rdflib': len(sub)}
        for fmt in ('PNG_LINK', 'SVG_LINK'):
            status, isi, dtk = kirim(rdfxml, 'PRINT_BOTH', fmt)
            simpan_html(keluar / 'html', f'contoh_{fmt.lower()}', isi)
            b = baca_hasil(isi)
            info.update({'lolos': b['lolos'], 'error': b['error'], 'peringatan': b['peringatan'],
                         'triple_w3c': b['triple_w3c']})
            for g in b['gambar']:
                tujuan = keluar / 'gambar' / f'contoh_graf.{g.rsplit(".", 1)[1]}'
                unduh(DASAR_GAMBAR + g, tujuan)
                info.setdefault('gambar', []).append(tujuan.name)
            print(f'  {fmt}: lolos={b["lolos"]} triple W3C={b["triple_w3c"]} rdflib={len(sub)} gambar={b["gambar"]}')
            time.sleep(a.jeda)
        ringkas['contoh'] = info

    if not a.hanya_contoh:
        print(f'[3] kosakata + seluruh dokumen (bagian paling banyak {a.maks_triple} triple, dipecah per subjek)')
        berkas = [KOSAKATA] + sorted((run / 'ttl').glob('*.ttl'))
        baris, bagian_semua = [], []
        for i, b in enumerate(berkas, 1):
            g = Graph()
            g.parse(b, format='turtle')
            nama = b.stem
            rdfxml_utuh = ke_rdfxml(g)
            (keluar / 'rdfxml' / f'{nama}.rdf').write_text(rdfxml_utuh, encoding='utf-8')
            g2 = Graph()
            g2.parse(data=rdfxml_utuh, format='xml')
            r = {'berkas': nama, 'triple_ttl': len(g), 'triple_rdfxml_rdflib': len(g2), 'bagian': 0, 'triple_w3c': 0,
                 'lolos': True, 'jumlah_error': 0, 'jumlah_peringatan': 0, 'pesan': '', 'gagal_kirim': 0,
                 'kb_rdfxml': round(len(rdfxml_utuh.encode('utf-8')) / 1024, 1)}
            for k, sub in enumerate(pecah(g, a.maks_triple), 1):
                rdfxml = ke_rdfxml(sub)
                nama_b = f'{nama}__b{k}'
                hasil_b = {'berkas': nama, 'bagian': k, 'triple_rdflib': len(sub),
                           'kb_rdfxml': round(len(rdfxml.encode('utf-8')) / 1024, 1)}
                isi = None
                for coba in (1, 2):
                    try:
                        status, isi, dtk = kirim(rdfxml, 'PRINT_TRIPLES')
                        hasil_b.update({'http': status, 'detik': dtk, 'percobaan': coba})
                        break
                    except Exception as e:  # dicatat, tidak dihentikan
                        hasil_b.update({'http': 'gagal', 'galat_kirim': str(e), 'percobaan': coba})
                        time.sleep(a.jeda * 2)
                r['bagian'] += 1
                if isi is None:
                    r['gagal_kirim'] += 1
                    r['lolos'] = False
                    bagian_semua.append(hasil_b)
                    print(f'      bagian {k}: GAGAL KIRIM {hasil_b["galat_kirim"]}')
                    continue
                simpan_html(keluar / 'html', nama_b, isi)
                h = baca_hasil(isi)
                hasil_b.update({'triple_w3c': h['triple_w3c'], 'lolos': h['lolos'], 'jumlah_error': len(h['error']),
                                'jumlah_peringatan': len(h['peringatan'])})
                bagian_semua.append(hasil_b)
                r['triple_w3c'] += h['triple_w3c']
                r['lolos'] = r['lolos'] and h['lolos']
                r['jumlah_error'] += len(h['error'])
                r['jumlah_peringatan'] += len(h['peringatan'])
                if h['error'] or h['peringatan']:
                    r['pesan'] = (r['pesan'] + ' | ' + ' | '.join(h['error'] + h['peringatan']))[:2000]
                time.sleep(a.jeda)
            r['sama'] = r['triple_w3c'] == len(g) and r['gagal_kirim'] == 0
            baris.append(r)
            print(f'  {i:2d}/{len(berkas)} {nama}: bagian={r["bagian"]} lolos={r["lolos"]} W3C={r["triple_w3c"]} '
                  f'ttl={len(g)} err={r["jumlah_error"]} warn={r["jumlah_peringatan"]} gagal_kirim={r["gagal_kirim"]}')
        kolom = ['berkas', 'triple_ttl', 'triple_rdfxml_rdflib', 'bagian', 'triple_w3c', 'sama', 'lolos', 'jumlah_error',
                 'jumlah_peringatan', 'gagal_kirim', 'pesan', 'kb_rdfxml']
        with open(keluar / 'per_berkas.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=kolom)
            w.writeheader()
            w.writerows(baris)
        kolom_b = ['berkas', 'bagian', 'triple_rdflib', 'triple_w3c', 'lolos', 'jumlah_error', 'jumlah_peringatan',
                   'kb_rdfxml', 'http', 'detik', 'percobaan', 'galat_kirim']
        with open(keluar / 'per_bagian.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=kolom_b)
            w.writeheader()
            w.writerows(bagian_semua)
        ringkas['berkas'] = {
            'jumlah': len(berkas), 'maks_triple_per_bagian': a.maks_triple, 'jumlah_bagian': len(bagian_semua),
            'bagian_gagal_kirim': sum(1 for x in bagian_semua if x.get('http') == 'gagal'),
            'berkas_lolos': sum(1 for r in baris if r['lolos']),
            'berkas_triple_sama': sum(1 for r in baris if r['sama']),
            'total_triple_ttl': sum(r['triple_ttl'] for r in baris),
            'total_triple_w3c': sum(r['triple_w3c'] for r in baris),
            'total_error': sum(r['jumlah_error'] for r in baris),
            'total_peringatan': sum(r['jumlah_peringatan'] for r in baris),
            'kb_bagian_terbesar': max(x['kb_rdfxml'] for x in bagian_semua),
        }

    (keluar / 'ringkasan.json').write_text(json.dumps(ringkas, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in ringkas.items() if k != 'uji_kontrol'}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
