"""Antarmuka kueri CQ versi 2 (revisi reviewer #25): tampilan saja yang berubah.

Untuk CQ10a (Q15) dan CQ10b (Q16), halaman hasil memisahkan:
  - Jawaban (yang dinilai): peraturan yang dicabut/diubah oleh X (arah keluar), atau kalimat bahwa graf tidak mencatat
    peraturan seperti itu;
  - Konteks (tidak dinilai): relasi masuk, yaitu peraturan yang mencabut/mengubah X.
Mesin jawaban tetap chatbot.Chatbot.jawab (tidak diubah), dan penilaian (nilai_cq.py) memang hanya mengambil arah keluar,
jadi skor tidak berubah. kueri_cq_pilih.py yang lama juga tidak diubah.

python kueri_cq_pilih_v2.py [--run ...] [--kunci ...] [--port 5002]
"""
import argparse
import html
from pathlib import Path

import chatbot as cb
import kueri_cq_pilih as v1

ARAH = {'Q15': ('mencabut', 'dicabut oleh', 'dicabut'), 'Q16': ('mengubah', 'diubah oleh', 'diubah')}


class Antarmuka2(v1.Antarmuka):
    def halaman_hasil(self, no):
        k = self.per_no.get(no)
        if k is None:
            return super().halaman_hasil(no)
        e = html.escape
        o = self.bot.jawab(k['pertanyaan'])
        niat = o.get('niat')
        if niat not in ARAH:
            return super().halaman_hasil(no)
        keluar, masuk, kata = ARAH[niat]
        nama = self.nama[k['id_peraturan']]
        dinilai, konteks = [], []
        for b in o['jawaban']:
            if f' {masuk} ' in b:
                konteks.append(b)
            else:
                dinilai.append(b)
        if not any(f' {keluar} ' in b for b in dinilai):
            dinilai.insert(0, f'Graf tidak mencatat peraturan yang {kata} oleh {nama}.')
        jaw = ''.join(f'<div>{e(b)}</div>' for b in dinilai)
        ktk = ''.join(f'<div>{e(b)}</div>' for b in konteks) or '<div>-</div>'
        bentuk = dict(v1.CQ)[k['cq']]
        return f'''<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hasil kueri {e(k["cq"])}</title>{v1.GAYA}</head><body>
<header class="kepala"><div class="isi">
<span class="lencana">Hasil kueri &middot; {e(k["cq"])}</span>
<h1>{e(nama)}</h1>
<p>{e(bentuk)}</p>
</div></header>
<main class="utama">
<section class="kartu">
<div class="judul-bagian">Pertanyaan</div>
<span class="chip">{e(k["cq"])}</span><span class="chip biru">Templat {e(niat)} &middot; {e(o.get("uraian_niat", ""))}</span><span class="chip abu">{o.get("detik")} detik</span>
<div class="tanya">{e(k["pertanyaan"])}</div>
</section>
<section class="kartu">
<div class="judul-bagian">Jawaban (dinilai)</div>
<div class="jaw">{jaw}</div>
</section>
<section class="kartu">
<div class="judul-bagian">Konteks: relasi masuk (tidak dinilai)</div>
<div class="jaw" style="border-left-color:#94a3b8;background:#f8fafc">{ktk}</div>
</section>
<section class="kartu">
<div class="judul-bagian">Kueri SPARQL yang dijalankan ({len(o["sparql"])})</div>
<pre>{e((chr(10) * 2).join(o["sparql"]))}</pre>
</section>
<section class="kartu">
<div class="judul-bagian">IRI sumber ({len(o["sumber"])})</div>
<pre class="terang">{e(chr(10).join(o["sumber"]))}</pre>
</section>
<div class="aksi" style="gap:10px"><a class="tombol sekunder" href="/?cq={e(k["cq"])}&amp;id={e(k["id_peraturan"])}">&larr; Ubah pilihan</a></div>
<div class="kaki">Graf RDF: {e(self.info)}</div>
</main>
</body></html>'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run')
    ap.add_argument('--kunci')
    ap.add_argument('--port', type=int, default=5002)
    a = ap.parse_args()
    run = Path(a.run) if a.run else cb.run_terakhir(cb.HASIL_EKSTRAKSI)
    kunci = Path(a.kunci) if a.kunci else v1.kunci_terakhir()
    v1.layani(Antarmuka2(run, kunci), a.port)


if __name__ == '__main__':
    main()
