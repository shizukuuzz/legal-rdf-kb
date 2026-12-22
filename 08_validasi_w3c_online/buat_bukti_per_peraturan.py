"""Bukti validasi W3C per peraturan: satu folder per berkas (kosakata + 50 peraturan) berisi log dan respons asli W3C.

Untuk setiap berkas:
- log.txt                : ringkasan per bagian (triple rdflib, triple W3C, hasil, pesan, waktu simpan respons, sha256)
- respons_bagian_<k>.html: halaman hasil asli dari W3C untuk bagian k
- respons_bagian_<k>.png : tangkapan bagian atas halaman itu (keluaran cetak_bukti.py)
- dikirim.rdf            : RDF/XML utuh berkas itu (sebelum dipecah)
Selain itu, dokumen RDF/XML yang dikembalikan W3C di dalam respons ("The original RDF/XML document") diambil lagi,
dibaca dengan rdflib, digabung untuk semua bagian, lalu dibandingkan triple demi triple dengan berkas Turtle asal.
Hasilnya ditulis di log.txt dan di bukti/per_peraturan/ringkasan_per_peraturan.csv. Tidak ada kiriman ke W3C.

python buat_bukti_per_peraturan.py hasil/<waktu> <folder run ekstraksi>
"""
import csv
import gzip
import hashlib
import html
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rdflib import Graph  # noqa: E402
from rdflib.compare import to_isomorphic  # noqa: E402

from konfigurasi import KOSAKATA  # noqa: E402

run = Path(sys.argv[1]).resolve()
run_ekstraksi = Path(sys.argv[2]).resolve()
bukti = run / 'bukti'
akar = bukti / 'per_peraturan'
akar.mkdir(parents=True, exist_ok=True)
ringkas = json.loads((run / 'ringkasan.json').read_text(encoding='utf-8'))
RX_SUMBER = re.compile(r"<h3><a name='source' id='source'>The original RDF/XML document</a></h3><pre>(.*?)</pre>", re.S)
RX_PESAN = re.compile(r'((?:Error|Warning):\s*\{[EW]\d+\}[^<]*)')

bagian = list(csv.DictReader(open(run / 'per_bagian.csv', encoding='utf-8')))
per_berkas = {r['berkas']: r for r in csv.DictReader(open(run / 'per_berkas.csv', encoding='utf-8'))}
baris_ringkas = []

for nama, r in per_berkas.items():
    folder = akar / nama
    folder.mkdir(exist_ok=True)
    asal = KOSAKATA if nama == 'kosakata_odh' else run_ekstraksi / 'ttl' / f'{nama}.ttl'
    g_asal = Graph()
    g_asal.parse(asal, format='turtle')
    shutil.copyfile(run / 'rdfxml' / f'{nama}.rdf', folder / 'dikirim.rdf')
    g_kembali = Graph()
    log = [f'Bukti validasi W3C RDF Validator untuk: {nama}',
           f'Layanan            : {ringkas["layanan"]} ({ringkas["parser"]})',
           f'Run validasi       : {run.name}',
           f'Berkas Turtle asal : {asal}',
           f'Triple Turtle      : {r["triple_ttl"]}  | triple RDF/XML dibaca ulang rdflib: {r["triple_rdfxml_rdflib"]}',
           f'Jumlah kiriman     : {r["bagian"]} (paling banyak {ringkas["berkas"]["maks_triple_per_bagian"]} triple, dipecah per subjek)',
           '']
    for b in [x for x in bagian if x['berkas'] == nama]:
        k = b['bagian']
        gz = run / 'html' / f'{nama}__b{k}.html.gz'
        isi = gzip.open(gz, 'rt', encoding='utf-8').read()
        (folder / f'respons_bagian_{k}.html').write_text(isi, encoding='utf-8')
        png = bukti / 'png' / f'{nama}__b{k}.png'
        if png.exists():
            shutil.copyfile(png, folder / f'respons_bagian_{k}.png')
        waktu = datetime.fromtimestamp(gz.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')
        m = RX_SUMBER.search(isi)
        n_kembali = None
        if m:
            potong = re.split(r'<a name="\d+">\d+</a>: ?', m.group(1))            # penanda nomor baris dari W3C
            teks = '\n'.join(html.unescape(x) for x in potong[1:])
            gb = Graph()
            gb.parse(data=teks.strip(), format='xml')
            n_kembali = len(gb)
            for t in gb:
                g_kembali.add(t)
        pesan = [html.unescape(x).strip() for x in RX_PESAN.findall(isi)]
        lolos = 'validated successfully' in isi
        log += [f'Bagian {k}:',
                f'  waktu respons disimpan : {waktu}',
                f'  HTTP                   : {b["http"]} (percobaan ke-{b["percobaan"]}, {b["detik"]} detik)',
                f'  ukuran RDF/XML         : {b["kb_rdfxml"]} KB',
                f'  triple dikirim (rdflib): {b["triple_rdflib"]}',
                f'  triple menurut W3C     : {b["triple_w3c"]}',
                f'  dokumen dikembalikan W3C dibaca ulang: {n_kembali} triple',
                f'  hasil W3C              : {"Your RDF document validated successfully." if lolos else "TIDAK LOLOS"}',
                f'  pesan error/peringatan : {"; ".join(pesan) if pesan else "tidak ada"}',
                f'  sha256 respons         : {hashlib.sha256(isi.encode("utf-8")).hexdigest()}',
                '']
    sama_isi = to_isomorphic(g_kembali) == to_isomorphic(g_asal)
    log += ['Pemeriksaan isi:',
            f'  gabungan dokumen yang dikembalikan W3C: {len(g_kembali)} triple; Turtle asal: {len(g_asal)} triple',
            f'  isi sama triple demi triple (graf isomorfik): {"YA" if sama_isi else "TIDAK"}',
            f'KESIMPULAN: {"LOLOS" if r["lolos"] == "True" and r["sama"] == "True" and sama_isi else "PERLU DICEK"} '
            f'(error {r["jumlah_error"]}, peringatan {r["jumlah_peringatan"]}, kiriman gagal {r["gagal_kirim"]})']
    (folder / 'log.txt').write_text('\n'.join(log) + '\n', encoding='utf-8')
    baris_ringkas.append({'berkas': nama, 'kiriman': r['bagian'], 'triple_turtle': len(g_asal), 'triple_w3c': r['triple_w3c'],
                          'triple_dikembalikan_w3c': len(g_kembali), 'isi_sama': sama_isi, 'lolos': r['lolos'],
                          'error': r['jumlah_error'], 'peringatan': r['jumlah_peringatan']})
    print(nama, len(g_asal), r['triple_w3c'], len(g_kembali), sama_isi, flush=True)

with open(akar / 'ringkasan_per_peraturan.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(baris_ringkas[0]))
    w.writeheader()
    w.writerows(baris_ringkas)
print('berkas:', len(baris_ringkas), '| isi sama:', sum(b['isi_sama'] for b in baris_ringkas),
      '| lolos:', sum(b['lolos'] == 'True' for b in baris_ringkas))
