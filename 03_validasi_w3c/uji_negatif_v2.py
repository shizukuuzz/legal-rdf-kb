"""Uji negatif V2 (bolak-balik N-Triples), dengan syarat lolos yang sama persis dengan validasi_w3c.py:
    RIOT tanpa galat, jumlah triple RIOT = jumlah triple Turtle, dan himpunan triple sama.

Berkas kontrol dibuat dari N-Triples hasil ekspor ulang satu dokumen:
  K0 salinan utuh                                   -> harus lolos (kontrol positif)
  K1 satu triple dibuang                             -> harus ditolak (jumlah berbeda)
  K2 satu literal diubah, jumlah triple tetap sama   -> harus ditolak (isi berbeda walau jumlah sama)

python uji_negatif_v2.py <folder run ekstraksi> [nama berkas ttl]
Keluaran: 03_validasi_w3c/hasil/<waktu>_uji_negatif_v2/
"""
import json, sys
from pathlib import Path
from rdflib import Graph, Literal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validasi_w3c as V  # noqa: E402

# salinan folder eksperimen ini berada satu tingkat lebih dangkal daripada lokasi asal; konfigurasi.PAKET menunjuk ke atasnya
if not V.FUSEKI_JAR.exists():
    V.FUSEKI_JAR = Path(__file__).resolve().parents[2] / 'paket_paper_python' / 'alat' / 'fuseki' / \
        'apache-jena-fuseki-3.17.0' / 'fuseki-server.jar'


def lolos_v2(g, f_nt, r):
    rn = r.get(str(f_nt), {})
    g2 = Graph().parse(f_nt, format='nt')
    return {'galat_riot': len(rn.get('galat', [])), 'triple_riot': rn.get('triple'), 'triple_turtle': len(g),
            'himpunan_sama': set(g) == set(g2),
            'lolos': (not rn.get('galat')) and rn.get('triple') == len(g) and set(g) == set(g2)}


def main(run, nama='uu-15-2006.ttl'):
    out = V.HASIL_VALIDASI / f'{V.cap_waktu()}_uji_negatif_v2'
    out.mkdir(parents=True)
    g = Graph().parse(Path(run) / 'ttl' / nama, format='turtle')
    baris = sorted(g.serialize(format='nt', encoding='utf-8').decode('utf-8').splitlines())
    baris = [b for b in baris if b.strip()]
    k0 = out / 'K0_utuh.nt'
    k0.write_text('\n'.join(baris) + '\n', encoding='utf-8')
    k1 = out / 'K1_satu_triple_dibuang.nt'
    k1.write_text('\n'.join(baris[1:]) + '\n', encoding='utf-8')
    # K2: ganti satu literal teks (objek berbahasa @id) dengan teks lain; jumlah baris tetap
    g2 = Graph()
    diganti = None
    for s, p, o in g:
        if diganti is None and isinstance(o, Literal) and o.language == 'id':
            g2.add((s, p, Literal(str(o) + ' X', lang='id')))
            diganti = (str(s), str(p))
        else:
            g2.add((s, p, o))
    k2 = out / 'K2_satu_literal_diubah.nt'
    g2.serialize(k2, format='nt', encoding='utf-8')
    r, _ = V.riot([k0, k1, k2])     # satu panggilan RIOT untuk ketiga berkas, seperti validasi_w3c.py
    hasil = {'dokumen': nama, 'run': str(run), 'literal_diubah_pada': diganti,
             'K0_utuh': lolos_v2(g, k0, r), 'K1_satu_triple_dibuang': lolos_v2(g, k1, r),
             'K2_satu_literal_diubah': lolos_v2(g, k2, r)}
    hasil['uji_negatif_v2_berhasil'] = (hasil['K0_utuh']['lolos'] and not hasil['K1_satu_triple_dibuang']['lolos']
                                        and not hasil['K2_satu_literal_diubah']['lolos'])
    (out / 'hasil.json').write_text(json.dumps(hasil, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(hasil, ensure_ascii=False, indent=1))
    print(f'keluaran: {out}')


if __name__ == '__main__':
    main(*sys.argv[1:3])
