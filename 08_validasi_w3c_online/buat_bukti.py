"""Rekam jejak validasi daring W3C: buka semua respons W3C (html.gz) menjadi halaman .html biasa dan susun index.html.

Tidak mengirim apa pun ke W3C; hanya membaca folder run `hasil/<waktu>/` yang sudah ada.
Waktu pada tabel = waktu berkas respons disimpan di komputer (respons ditulis segera setelah diterima dari W3C).

python buat_bukti.py hasil/<waktu>
"""
import csv
import gzip
import html
import json
import sys
from datetime import datetime
from pathlib import Path

run = Path(sys.argv[1]).resolve()
bukti = run / 'bukti'
(bukti / 'respons').mkdir(parents=True, exist_ok=True)
ringkas = json.loads((run / 'ringkasan.json').read_text(encoding='utf-8'))


def buka(nama):
    """Salin respons W3C ke bukti/respons/<nama>.html; kembalikan (path relatif, waktu simpan)."""
    gz = run / 'html' / f'{nama}.html.gz'
    if not gz.exists():
        return None, ''
    isi = gzip.open(gz, 'rt', encoding='utf-8').read()
    tujuan = bukti / 'respons' / f'{nama}.html'
    tujuan.write_text(isi, encoding='utf-8')
    waktu = datetime.fromtimestamp(gz.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')
    return f'respons/{nama}.html', waktu


def sel(x):
    return f'<td>{html.escape(str(x))}</td>'


baris = []
# uji kontrol
for nama, info in ringkas.get('uji_kontrol', {}).items():
    rel, w = buka(nama)
    baris.append(('kontrol', nama, '', '', info.get('triple_w3c', ''), 'lolos' if info['lolos'] else 'DITOLAK',
                  len(info.get('error', [])), 'ya' if info['sesuai_harapan'] else 'TIDAK', w, rel))
# contoh
c = ringkas.get('contoh')
if c:
    for fmt in ('png_link', 'svg_link'):
        rel, w = buka(f'contoh_{fmt}')
        baris.append(('contoh', f'UU 15/2006 Pasal 10 ({fmt})', '', c['triple_rdflib'], c['triple_w3c'],
                      'lolos' if c['lolos'] else 'DITOLAK', len(c['error']), 'ya' if c['triple_w3c'] == c['triple_rdflib'] else 'TIDAK', w, rel))
# berkas per bagian
for b in csv.DictReader(open(run / 'per_bagian.csv', encoding='utf-8')):
    rel, w = buka(f"{b['berkas']}__b{b['bagian']}")
    baris.append(('berkas', b['berkas'], b['bagian'], b['triple_rdflib'], b.get('triple_w3c', ''),
                  'lolos' if b.get('lolos') == 'True' else 'DITOLAK', b.get('jumlah_error', ''),
                  'ya' if b.get('triple_w3c') == b['triple_rdflib'] else 'TIDAK', w, rel))

rb = ringkas.get('berkas', {})
kepala = ['jenis', 'berkas', 'bagian', 'triple rdflib', 'triple W3C', 'hasil W3C', 'error', 'sesuai', 'waktu simpan', 'respons W3C']
isi_tabel = '\n'.join('<tr>' + ''.join(sel(x) for x in r[:-1]) +
                      (f'<td><a href="{r[-1]}">buka</a></td>' if r[-1] else '<td>-</td>') + '</tr>' for r in baris)
gambar = ''.join(f'<li><a href="../gambar/{g}">{g}</a></li>' for g in (c or {}).get('gambar', []))
halaman = f'''<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8"><title>Rekam jejak validasi W3C RDF Validator</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:#222}} table{{border-collapse:collapse;font-size:13px}}
td,th{{border:1px solid #bbb;padding:3px 7px}} th{{background:#eee}} code{{background:#f3f3f3}}</style></head><body>
<h1>Rekam jejak validasi daring: W3C RDF Validator</h1>
<p>Layanan: <code>{html.escape(ringkas['layanan'])}</code> (parser {html.escape(ringkas['parser'])}).
Run ekstraksi: <code>{html.escape(ringkas['run_ekstraksi'])}</code>. Folder run validasi: <code>{html.escape(run.name)}</code>.
User-Agent: <code>{html.escape(ringkas['user_agent'])}</code>, jeda {ringkas['jeda_detik']} detik antarkiriman.</p>
<p>Ringkasan: {rb.get('jumlah')} berkas (kosakata + 50 dokumen) dikirim dalam {rb.get('jumlah_bagian')} kiriman
(paling banyak {rb.get('maks_triple_per_bagian')} triple per kiriman, dipecah per subjek);
berkas lolos {rb.get('berkas_lolos')}/{rb.get('jumlah')}; jumlah triple sama {rb.get('berkas_triple_sama')}/{rb.get('jumlah')};
total triple rdflib {rb.get('total_triple_ttl')}, total triple W3C {rb.get('total_triple_w3c')};
error {rb.get('total_error')}, peringatan {rb.get('total_peringatan')}, kiriman gagal {rb.get('bagian_gagal_kirim')}.</p>
<p>Kolom <i>respons W3C</i> membuka halaman hasil asli dari server W3C (disimpan apa adanya). Kontrol rusak harus DITOLAK
(error E201) sebagai bukti bahwa validator memang menolak RDF/XML yang salah.</p>
<p>Gambar graf dari W3C (GraphViz) untuk potongan contoh:</p><ul>{gambar}</ul>
<table><tr>{''.join(f'<th>{k}</th>' for k in kepala)}</tr>
{isi_tabel}
</table></body></html>'''
(bukti / 'index.html').write_text(halaman, encoding='utf-8')
print('tersimpan:', bukti / 'index.html', '|', len(baris), 'baris,', len(list((bukti / 'respons').glob('*.html'))), 'halaman respons')
