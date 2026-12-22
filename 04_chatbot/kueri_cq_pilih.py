"""Antarmuka kueri competency question (CQ) dengan pilihan, tanpa mengetik pertanyaan dan tanpa LLM.

Halaman awal: pengguna memilih (1) pertanyaan CQ dan (2) peraturan; untuk CQ4-CQ7 muncul pilihan ketiga (Bab, Pasal,
atau Pasal-ayat). Tombol "Jalankan kueri" membuka halaman hasil: jawaban, templat kueri, kueri SPARQL yang dijalankan,
dan IRI sumber.

Daftar pertanyaan diambil dari kunci CQ (kunci_cq.csv, 4.506 pertanyaan yang dipakai pada evaluasi), dan jawabannya
dihasilkan oleh mesin yang sama dengan evaluasi (chatbot.Chatbot.jawab), sehingga hasil di layar sama dengan hasil
evaluasi. chatbot.py tidak diubah.

Parameter alamat untuk tangkapan layar: /?cq=CQ10a&id=UU_15_Tahun_2006 memilih nilai awal; /hasil?no=<no> membuka hasil.

python kueri_cq_pilih.py [--run ..\\02_ekstraksi\\hasil\\20261213_154926] [--kunci ..\\07_evaluasi_cq\\kunci\\20261213_202655\\kunci_cq.csv] [--port 5002]
"""
import argparse
import csv
import html
import json
import time
from pathlib import Path

import chatbot as cb

AKAR = Path(__file__).resolve().parents[1]
FOLDER_KUNCI = AKAR / '07_evaluasi_cq' / 'kunci'

# bentuk umum pertanyaan per CQ (X = peraturan, B = Bab, Y = Pasal, Z = ayat), sama dengan bentuk di kunci CQ
CQ = [('CQ1', 'Apa judul, jenis, nomor, dan tahun X?'),
      ('CQ2', 'Berapa jumlah Bab, Pasal, dan ayat X?'),
      ('CQ3', 'Apa saja Bab di X beserta judulnya?'),
      ('CQ4', 'Pasal apa saja di Bab B X?'),
      ('CQ5', 'Apa bunyi Pasal Y X?'),
      ('CQ6', 'Apa bunyi Pasal Y ayat (Z) X?'),
      ('CQ7', 'Apa penjelasan Pasal Y X?'),
      ('CQ8', 'Apa pertimbangan (Menimbang) X?'),
      ('CQ9', 'Apa dasar hukum (Mengingat) X?'),
      ('CQ10a', 'Peraturan apa yang dicabut oleh X?'),
      ('CQ10b', 'Peraturan apa yang diubah oleh X?'),
      ('CQ11a', 'Kapan, di mana, dan oleh siapa X ditetapkan?'),
      ('CQ11b', 'Kapan, di mana, dan oleh siapa X diundangkan?'),
      ('CQ12', 'Kapan X mulai berlaku?'),
      ('CQ13', 'Di Lembaran Negara atau Berita Negara/Daerah mana X ditempatkan?')]
PERLU_UNIT = {'CQ4': 'Bab', 'CQ5': 'Pasal', 'CQ6': 'Pasal dan ayat', 'CQ7': 'Pasal'}

GAYA = '''<style>
:root{--ungu:#4f46e5;--biru:#0ea5e9;--tinta:#0f172a;--abu:#64748b;--garis:#e2e8f0;--latar:#f5f7fb;--kartu:#ffffff}
*{box-sizing:border-box}
body{margin:0;font-family:"Segoe UI",Inter,system-ui,Arial,sans-serif;color:var(--tinta);
 background:radial-gradient(1200px 500px at 10% -10%,#e0e7ff 0,transparent 60%),
            radial-gradient(900px 400px at 110% 0,#e0f2fe 0,transparent 55%),var(--latar);min-height:100vh}
.kepala{background:linear-gradient(120deg,#312e81 0%,#4f46e5 45%,#0ea5e9 100%);color:#fff;padding:34px 0 70px}
.kepala .isi{max-width:920px;margin:0 auto;padding:0 24px}
.lencana{display:inline-block;font-size:12px;letter-spacing:.06em;text-transform:uppercase;background:rgba(255,255,255,.16);
 border:1px solid rgba(255,255,255,.28);padding:4px 10px;border-radius:999px;margin-bottom:12px}
.kepala h1{font-size:26px;line-height:1.25;margin:0 0 8px;font-weight:700}
.kepala p{margin:0;font-size:14.5px;color:#e0e7ff;max-width:720px;line-height:1.55}
.utama{max-width:920px;margin:-46px auto 40px;padding:0 24px}
.kartu{background:var(--kartu);border:1px solid var(--garis);border-radius:18px;padding:26px 28px;
 box-shadow:0 10px 30px rgba(15,23,42,.08),0 2px 6px rgba(15,23,42,.04);margin-bottom:18px}
.langkah{display:flex;gap:14px;align-items:flex-start;margin:0 0 20px}
.nomor{flex:0 0 30px;height:30px;border-radius:50%;background:linear-gradient(135deg,var(--ungu),var(--biru));color:#fff;
 font-weight:700;font-size:14px;display:flex;align-items:center;justify-content:center;margin-top:24px;box-shadow:0 4px 10px rgba(79,70,229,.3)}
.bidang{flex:1}
label{display:block;font-size:13px;font-weight:700;color:#334155;margin:0 0 7px;letter-spacing:.01em}
select{width:100%;appearance:none;-webkit-appearance:none;padding:12px 42px 12px 14px;font-size:15px;color:var(--tinta);
 border:1.5px solid var(--garis);border-radius:12px;background:#f8fafc url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='14' height='14' viewBox='0 0 24 24' fill='none' stroke='%234f46e5' stroke-width='2.5'%3E%3Cpath d='M6 9l6 6 6-6'/%3E%3C/svg%3E") no-repeat right 14px center;
 transition:border-color .15s,box-shadow .15s;cursor:pointer}
select:hover{border-color:#c7d2fe} select:focus{outline:none;border-color:var(--ungu);box-shadow:0 0 0 4px rgba(79,70,229,.15);background-color:#fff}
.aksi{display:flex;justify-content:flex-end;margin-top:6px}
button,a.tombol{display:inline-flex;align-items:center;gap:8px;padding:12px 22px;font-size:15px;font-weight:600;border:0;border-radius:12px;
 color:#fff;background:linear-gradient(135deg,var(--ungu),var(--biru));cursor:pointer;text-decoration:none;
 box-shadow:0 8px 18px rgba(79,70,229,.28);transition:transform .12s,box-shadow .12s}
button:hover,a.tombol:hover{transform:translateY(-1px);box-shadow:0 12px 24px rgba(79,70,229,.34)}
button:disabled{background:#cbd5e1;box-shadow:none;cursor:default;transform:none}
a.sekunder{background:#fff;color:var(--ungu);border:1.5px solid #c7d2fe;box-shadow:none}
#catatan{font-size:13px;color:#b45309;background:#fffbeb;border:1px solid #fde68a;border-radius:10px;padding:9px 12px;margin:0 0 14px 44px}
#catatan:empty{display:none}
.chip{display:inline-block;font-size:12.5px;font-weight:600;padding:4px 10px;border-radius:999px;margin:0 6px 6px 0;
 background:#eef2ff;color:#3730a3;border:1px solid #e0e7ff}
.chip.biru{background:#e0f2fe;color:#075985;border-color:#bae6fd} .chip.abu{background:#f1f5f9;color:#334155;border-color:#e2e8f0}
.tanya{font-size:17px;font-weight:600;line-height:1.5;margin:10px 0 0}
.judul-bagian{font-size:12px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--abu);margin:0 0 12px}
.jaw{border-left:4px solid var(--ungu);background:linear-gradient(90deg,#f5f3ff,#fff 60%);border-radius:0 12px 12px 0;padding:14px 18px}
.jaw div{margin:3px 0;white-space:pre-wrap;font-size:15px;line-height:1.6}
pre{white-space:pre-wrap;word-break:break-word;font-family:Consolas,"Cascadia Code",monospace;font-size:12.5px;line-height:1.55;margin:0;
 background:#0f172a;color:#e2e8f0;padding:16px 18px;border-radius:12px}
pre.terang{background:#f8fafc;color:#0f172a;border:1px solid var(--garis)}
.kaki{text-align:center;font-size:12.5px;color:var(--abu);margin-top:6px}
</style>'''


def label_unit(slot):
    s = json.loads(slot or '{}')
    if 'B' in s:
        return f'Bab {s["B"]}'
    if 'Z' in s:
        return f'Pasal {s["Y"]} ayat ({s["Z"]})'
    if 'Y' in s:
        return f'Pasal {s["Y"]}'
    return ''


def kunci_terakhir():
    return max(FOLDER_KUNCI.iterdir(), key=lambda p: p.name) / 'kunci_cq.csv'


class Antarmuka:
    def __init__(self, run, berkas_kunci):
        t = time.perf_counter()
        self.bot = cb.Chatbot(run)
        self.kunci = list(csv.DictReader(open(berkas_kunci, encoding='utf-8')))
        self.per_no = {k['no']: k for k in self.kunci}
        # nama peraturan dari graf (rdfs:label), dipetakan lewat odh:idSumber = id_peraturan di kunci
        self.nama = {}
        for x in self.bot.korpus:
            ids = self.bot.g.value(x, cb.ODH('idSumber'))
            if ids is not None:
                self.nama[str(ids)] = self.bot.label(x)
        hilang = {k['id_peraturan'] for k in self.kunci} - set(self.nama)
        assert not hilang, f'id peraturan di kunci tidak ada di graf: {sorted(hilang)[:5]}'
        # pilihan: (cq, id) -> [(no, label unit)]
        self.pilihan = {}
        for k in self.kunci:
            self.pilihan.setdefault(f'{k["cq"]}|{k["id_peraturan"]}', []).append([k['no'], label_unit(k['slot'])])
        self.info = f'{len(self.bot.korpus)} peraturan, ' + f'{len(self.bot.g):,}'.replace(',', '.') + ' triple'
        print(f'graf dimuat: {self.info}; kunci: {len(self.kunci)} pertanyaan; {time.perf_counter() - t:.1f} detik',
              flush=True)

    def halaman_awal(self, cq_awal='', id_awal=''):
        e = html.escape
        opsi_cq = ''.join(f'<option value="{k}"{" selected" if k == cq_awal else ""}>{k} &mdash; {e(t)}</option>'
                          for k, t in CQ)
        opsi_per = ''.join(f'<option value="{e(i)}"{" selected" if i == id_awal else ""}>{e(n)}</option>'
                           for i, n in sorted(self.nama.items(), key=lambda kv: kv[1]))
        data = json.dumps({'pilihan': self.pilihan, 'unit': PERLU_UNIT}, ensure_ascii=False)
        return f'''<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kueri competency question (SPARQL)</title>{GAYA}</head><body>
<header class="kepala"><div class="isi">
<span class="lencana">Basis pengetahuan peraturan &middot; SPARQL</span>
<h1>Kueri Competency Question</h1>
<p>Pilih pertanyaan CQ dan peraturan, lalu jalankan. Pertanyaan diisikan ke templat kueri SPARQL dan dijalankan atas graf
RDF hasil ekstraksi ({e(self.info)}).</p>
</div></header>
<main class="utama">
<form class="kartu" action="/hasil" method="get">
<div class="langkah"><div class="nomor">1</div><div class="bidang">
<label for="cq">Pertanyaan (competency question)</label><select id="cq">{opsi_cq}</select></div></div>
<div class="langkah"><div class="nomor">2</div><div class="bidang">
<label for="per">Peraturan</label><select id="per">{opsi_per}</select></div></div>
<div class="langkah" id="kotak_unit" style="display:none"><div class="nomor">3</div><div class="bidang">
<label for="unit" id="label_unit">Unit</label><select id="unit" name="no"></select></div></div>
<input type="hidden" name="no" id="no_tunggal">
<div id="catatan"></div>
<div class="aksi"><button id="jalan">Jalankan kueri &rarr;</button></div>
</form>
<div class="kaki">Tanpa LLM &middot; templat kueri SPARQL &middot; 13 competency question</div>
</main>
<script>
const D={data};
const cq=document.getElementById('cq'),per=document.getElementById('per'),unit=document.getElementById('unit'),
 kotak=document.getElementById('kotak_unit'),tunggal=document.getElementById('no_tunggal'),
 catatan=document.getElementById('catatan'),jalan=document.getElementById('jalan');
function perbarui(){{
 const daftar=D.pilihan[cq.value+'|'+per.value]||[];const perlu=D.unit[cq.value];
 unit.innerHTML='';catatan.textContent='';jalan.disabled=daftar.length===0;
 if(daftar.length===0){{catatan.textContent='Peraturan ini tidak memiliki data untuk pertanyaan '+cq.value+' (misalnya tidak ada Bab, ayat, atau penjelasan pasal).';}}
 if(perlu){{kotak.style.display='';unit.disabled=false;tunggal.disabled=true;
  document.getElementById('label_unit').textContent=perlu;
  daftar.forEach(d=>{{const o=document.createElement('option');o.value=d[0];o.textContent=d[1];unit.appendChild(o);}});}}
 else{{kotak.style.display='none';unit.disabled=true;tunggal.disabled=false;tunggal.value=daftar.length?daftar[0][0]:'';}}
}}
cq.onchange=perbarui;per.onchange=perbarui;perbarui();
</script></body></html>'''

    def halaman_hasil(self, no):
        e = html.escape
        k = self.per_no.get(no)
        if k is None:
            return '<p>Nomor pertanyaan tidak dikenal. <a href="/">Kembali</a></p>'
        o = self.bot.jawab(k['pertanyaan'])
        unit = label_unit(k['slot'])
        bentuk = dict(CQ)[k['cq']]
        jaw = ''.join(f'<div>{e(b)}</div>' for b in o['jawaban'])
        return f'''<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hasil kueri {e(k["cq"])}</title>{GAYA}</head><body>
<header class="kepala"><div class="isi">
<span class="lencana">Hasil kueri &middot; {e(k["cq"])}</span>
<h1>{e(self.nama[k["id_peraturan"]])}</h1>
<p>{e(bentuk)}</p>
</div></header>
<main class="utama">
<section class="kartu">
<div class="judul-bagian">Pertanyaan</div>
<span class="chip">{e(k["cq"])}</span><span class="chip biru">Templat {e(o.get("niat") or "-")} &middot; {e(o.get("uraian_niat", ""))}</span>{('<span class="chip abu">' + e(unit) + '</span>') if unit else ''}<span class="chip abu">{o.get("detik")} detik</span>
<div class="tanya">{e(k["pertanyaan"])}</div>
</section>
<section class="kartu">
<div class="judul-bagian">Jawaban</div>
<div class="jaw">{jaw}</div>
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


def layani(ui, port):
    from flask import Flask, request
    app = Flask(__name__)

    @app.get('/')
    def utama():
        return ui.halaman_awal(request.args.get('cq', ''), request.args.get('id', ''))

    @app.get('/hasil')
    def hasil():
        return ui.halaman_hasil(request.args.get('no', ''))

    print(f'Kueri CQ (pilihan) siap di http://127.0.0.1:{port}/', flush=True)
    app.run(host='127.0.0.1', port=port, debug=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', help='folder run ekstraksi (berisi gabungan.ttl); bawaan: run terbaru')
    ap.add_argument('--kunci', help='kunci_cq.csv; bawaan: kunci terbaru di 07_evaluasi_cq/kunci')
    ap.add_argument('--port', type=int, default=5002)
    a = ap.parse_args()
    run = Path(a.run) if a.run else cb.run_terakhir(cb.HASIL_EKSTRAKSI)
    kunci = Path(a.kunci) if a.kunci else kunci_terakhir()
    layani(Antarmuka(run, kunci), a.port)


if __name__ == '__main__':
    main()
