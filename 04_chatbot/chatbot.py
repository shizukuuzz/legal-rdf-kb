"""Tahap 4: chatbot tanya-jawab peraturan berbasis SPARQL di localhost (tanpa LLM).

Alur: pertanyaan -> pengenalan niat (regex Q1-Q22) dan slot (peraturan X, Pasal Y, ayat Z, Bab B, kata K)
-> templat SPARQL -> dijalankan rdflib pada graf hasil ekstraksi -> jawaban + kueri + IRI sumber.
Slot peraturan dikenali dengan pola rujukan yang sama dengan tahap ekstraksi (02_ekstraksi/pola.py).

python chatbot.py --layani [--run <folder run ekstraksi>] [--port 5000]
python chatbot.py --uji    [--run <folder run ekstraksi>] [--keluaran <folder>]
"""
import argparse
import csv
import datetime
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

AKAR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AKAR))
sys.path.insert(0, str(AKAR / '02_ekstraksi'))
from rdflib import Graph, URIRef, Literal  # noqa: E402
from rdflib.namespace import RDF, RDFS  # noqa: E402

from konfigurasi import KOSAKATA, HASIL_EKSTRAKSI, HASIL_CHATBOT, NS_ODH, NS_DATA, cap_waktu, run_terakhir  # noqa: E402
from pola import rujukan_peraturan, slug_peraturan, KODE_KE_KELAS, JENIS, _NAMA_JENIS_RX, _DAERAH_RX  # noqa: E402

ODH = lambda n: URIRef(NS_ODH + n)  # noqa: E731
PREFIX = (f'PREFIX odh: <{NS_ODH}>\nPREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n'
          'PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>\n')

# ------------------------------------------------------------------ pengenalan slot
RX_SINGKAT = re.compile(r'(?P<j>\b(?:' + _NAMA_JENIS_RX + r'))(?P<d>' + _DAERAH_RX + r')\s+(?:No\.?\s*|Nomor\s+)?'
                        r'(?P<n>\d+[A-Za-z]?)\s*(?:/\s*|\s+[Tt]ahun\s+|\s+[Tt]h\.?\s*)(?P<t>(?:19|20)\d{2})\b', re.I)
RX_PASAL = re.compile(r'\bpasal\s+(\d+[A-Za-z]?|[IVXLC]+)\b(?!\s*(?:ayat\s*)?(?:sampai|s/d))', re.I)
RX_AYAT = re.compile(r'\bayat\s*\(?\s*(\d+[a-z]?)\s*\)?', re.I)
RX_BAB = re.compile(r'\bbab\s+([IVXLC]+|\d+)\b', re.I)
RX_KATA = re.compile(r'\bkata(?:\s+kunci)?\s*(?:["“\'‘]([^"”\'’]+)["”\'’]|(\S+))', re.I)
RX_TAHUN = re.compile(r'\b(?:19|20)\d{2}\b')

NIAT = [   # urutan penting: pola yang lebih khusus diuji lebih dulu
    ('Q8', r'\bkata\b|\bmemuat\b|\bmengandung\b'),
    ('Q22', r'penjelasan\s+umum'),
    ('Q21', r'penjelasan\b.*\bpasal|\bpasal\b.*\bdijelaskan'),
    ('Q13', r'(?:pasal|unit|ketentuan)\s+(?:apa|mana)(?:\s+saja)?\s+yang\s+merujuk|yang\s+merujuk\s+(?:ke\s+|kepada\s+)?pasal'),
    ('Q12', r'merujuk\s+(?:ke\s+|kepada\s+)?(?:pasal|apa|mana)|rujukan\s+(?:dari\s+)?pasal'),
    ('Q14', r'peraturan\s+(?:lain\s+)?(?:apa|mana)(?:\s+saja)?\s+yang\s+dirujuk|dirujuk\s+oleh|peraturan\s+yang\s+dirujuk'),
    ('Q11', r'sebagai\s+dasar\s+hukum|menjadikan\b.*\bdasar|yang\s+berdasarkan'),
    ('Q10', r'dasar\s+hukum|mengingat'),
    ('Q9', r'pertimbangan|menimbang|konsiderans'),
    ('Q15', r'cabut'),
    ('Q16', r'\bubah|diubah|mengubah|perubahan'),
    ('Q17', r'mulai\s+berlaku|berlaku\s+sejak|kapan\b.*\bberlaku'),
    ('Q19', r'diundangkan|pengundangan'),
    ('Q18', r'ditetapkan|disahkan|penetapan|pengesahan|menandatangani'),
    ('Q20', r'lembaran|berita\s+(?:negara|daerah)|ditempatkan|penempatan'),
    ('Q3', r'berapa\s+(?:jumlah|banyak)|jumlah\s+(?:bab|pasal|ayat)'),
    ('Q5', r'pasal\s+(?:apa|mana)(?:\s+saja)?\s+(?:di|dalam|pada)\s+bab'),
    ('Q4', r'\bbab\b'),
    ('Q7', r'\bpasal\b.*\bayat\b'),
    ('Q6', r'\bbunyi\b|\bisi\b|\bpasal\s+\S+'),
    ('Q2', r'peraturan\s+apa\s+saja|daftar\s+peraturan|berapa\s+peraturan|per\s+jenis'),
    ('Q1', r'judul|jenis|identitas|nomor|tahun|tentang'),
]
NIAT = [(k, re.compile(p, re.I)) for k, p in NIAT]
PERLU_X = {f'Q{i}' for i in range(1, 23)} - {'Q2', 'Q8'}
PERLU_PASAL = {'Q6', 'Q7', 'Q12', 'Q13', 'Q21'}

URAIAN = {'Q1': 'Identitas peraturan', 'Q2': 'Daftar peraturan per jenis dan tahun', 'Q3': 'Jumlah Bab, Pasal, Ayat',
          'Q4': 'Daftar Bab', 'Q5': 'Pasal dalam Bab', 'Q6': 'Bunyi Pasal', 'Q7': 'Bunyi ayat', 'Q8': 'Pasal yang memuat kata',
          'Q9': 'Konsiderans (Menimbang)', 'Q10': 'Dasar hukum (Mengingat)', 'Q11': 'Peraturan yang memakai X sebagai dasar hukum',
          'Q12': 'Rujukan keluar dari Pasal', 'Q13': 'Rujukan masuk ke Pasal', 'Q14': 'Peraturan lain yang dirujuk',
          'Q15': 'Relasi pencabutan', 'Q16': 'Relasi perubahan', 'Q17': 'Mulai berlaku', 'Q18': 'Penetapan/pengesahan',
          'Q19': 'Pengundangan', 'Q20': 'Penempatan (Lembaran/Berita)', 'Q21': 'Penjelasan Pasal', 'Q22': 'Penjelasan umum'}


def lit(s):
    return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"').replace('\n', ' ') + '"'


def ls(s):
    """Literal xsd:string (odh:nomor bertipe xsd:string; rdflib membedakannya dari literal polos)."""
    return lit(s) + '^^xsd:string'


def kunci_nomor(n):
    n = str(n or '')
    m = re.match(r'(\d+)(.*)$', n)
    if m:
        return (0, int(m.group(1)), m.group(2))
    rom = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100}
    if n and all(c in rom for c in n.upper()):
        v = [rom[c] for c in n.upper()]
        return (1, sum(-a if i + 1 < len(v) and a < v[i + 1] else a for i, a in enumerate(v)), '')
    return (2, 0, n)


def niat(q):
    for k, rx in NIAT:
        if rx.search(q):
            return k
    return None


# ------------------------------------------------------------------ mesin tanya-jawab
class Chatbot:
    def __init__(self, run):
        self.run = Path(run)
        self.g = Graph()
        self.g.parse(self.run / 'gabungan.ttl', format='turtle')
        self.g.parse(KOSAKATA, format='turtle')
        self.g.bind('odh', NS_ODH)
        self.korpus = sorted(self.g.subjects(ODH('idSumber'), None), key=str)
        self.label_kelas = {c: str(l) for c, l in self.g.subject_objects(RDFS.label) if str(c).startswith(NS_ODH)}

    # --- utilitas graf
    def q(self, teks, log):
        kueri = PREFIX + teks.strip()
        log.append(teks.strip())
        return list(self.g.query(kueri))

    def label(self, u):
        v = self.g.value(u, RDFS.label)
        return str(v) if v is not None else str(u).rsplit('/', 1)[-1]

    def kelas(self, u):
        return {str(c)[len(NS_ODH):] for c in self.g.objects(u, RDF.type) if str(c).startswith(NS_ODH)}

    def nama_unit(self, u):
        """Nama unit yang dapat dibaca: '<peraturan>, Pasal 5 ayat (1) huruf a'."""
        bag, x, seen = [], u, set()
        while x is not None and x not in seen:
            seen.add(x)
            k = self.kelas(x)
            lb = self.label(x)
            if k & {'Pasal', 'PenjelasanPasal'}:
                bag.append(('Penjelasan ' if 'PenjelasanPasal' in k else '') + re.sub(r'[.:]$', '', lb))
                if 'PenjelasanPasal' in k:
                    break
            elif 'Ayat' in k:
                bag.append('ayat ' + lb)
            elif 'Rincian' in k:
                n = self.g.value(x, ODH('nomor'))
                bag.append(('huruf ' if n and str(n).isalpha() else 'angka ') + str(n) if n else 'rincian')
            elif 'KutipanPerubahan' in k:
                bag.append('kutipan')
            elif k & {'ButirKonsiderans'}:
                bag.append('Menimbang ' + lb)
            elif k & {'ButirDasarHukum'}:
                bag.append('Mengingat ' + lb)
            elif k & {'PenjelasanUmum', 'PenjelasanUnit', 'PenjelasanLain', 'Bab', 'Bagian', 'Paragraf', 'Buku', 'BagianKhusus'}:
                if not bag:
                    bag.append(lb)
                if not k & {'PenjelasanUnit'}:
                    break
            elif k & {'Pembukaan', 'BatangTubuh', 'Penutup', 'Penjelasan'} or self.g.value(x, ODH('idSumber')) is not None:
                if not bag:
                    bag.append(lb)
                break
            x = self.g.value(x, ODH('bagianDari'))
        per = self.g.value(u, ODH('termasukPeraturan'))
        isi = ' '.join(reversed(bag))
        return f'{self.label(per)}, {isi}' if per is not None else isi

    def pasal_induk(self, u):
        x, seen = u, set()
        while x is not None and x not in seen:
            seen.add(x)
            if 'Pasal' in self.kelas(x):
                return x
            x = self.g.value(x, ODH('bagianDari'))
        return None

    def susun_teks(self, akar, log):
        """Teks unit beserta seluruh unit di bawahnya, urut menurut odh:urutan."""
        baris = self.q(f'''SELECT ?u ?induk ?lbl ?teks ?tp ?ur WHERE {{
  ?u odh:bagianDari+ <{akar}> ; odh:bagianDari ?induk .
  OPTIONAL {{ ?u rdfs:label ?lbl }} OPTIONAL {{ ?u odh:teks ?teks }}
  OPTIONAL {{ ?u odh:teksPenutup ?tp }} OPTIONAL {{ ?u odh:urutan ?ur }} }}''', log)
        anak, info = defaultdict(list), {}
        for u, induk, lbl, teks, tp, ur in baris:
            if u not in info:
                info[u] = (str(lbl or ''), str(teks or ''), str(tp or ''), int(ur) if ur is not None else 10 ** 6)
                anak[induk].append(u)
        out = []

        def tulis(u, d):
            lbl, teks, tp, _ = info.get(u, ('', '', '', 0))
            if u != akar:
                out.append('  ' * d + (lbl + ' ' if lbl else '') + teks.replace('\n', ' '))
            for a in sorted(anak.get(u, []), key=lambda a: (info[a][3], str(a))):
                tulis(a, d + (0 if u == akar else 1))
            if tp:
                out.append('  ' * d + tp.replace('\n', ' '))
        t0 = self.g.value(akar, ODH('teks'))
        if t0:
            out.append(str(t0).replace('\n', ' '))
        tulis(akar, 0)          # teksPenutup akar ikut ditulis di akhir tulis()
        return [b for b in out if b.strip()]

    # --- slot
    def cari_peraturan(self, q, log):
        hasil = []
        for teks in dict.fromkeys([q, RX_SINGKAT.sub(lambda m: f"{m['j']}{m['d']} Nomor {m['n']} Tahun {m['t']}", q)]):
            for r in rujukan_peraturan(teks):
                iri = URIRef(NS_DATA + slug_peraturan(r['kode'], r['nomor'], r['tahun'], r['daerah']))
                if (iri, None, None) in self.g or (None, None, iri) in self.g:
                    hasil.append(iri)
                elif r['kode'].startswith('perda'):      # Perda tanpa nama daerah: cari menurut nomor, tahun, dan kelas
                    kelas = {'perda': ['PeraturanDaerahProvinsi', 'PeraturanDaerahKabupatenKota']}.get(r['kode'], [r['kelas']])
                    for (p,) in self.q(f'''SELECT ?p WHERE {{ VALUES ?k {{ {' '.join('odh:' + k for k in kelas)} }}
  ?p a ?k ; odh:nomor {ls(r['nomor'])} ; odh:tahun {r['tahun']} . }}''', log):
                        hasil.append(p)
            if hasil:
                break
        return list(dict.fromkeys(hasil))

    def cari_pasal(self, x, nomor, log):
        r = self.q(f'''SELECT ?p WHERE {{ ?p a odh:Pasal ; odh:termasukPeraturan <{x}> ; odh:nomor {ls(nomor)} .
  FILTER NOT EXISTS {{ ?p odh:dikutip true }} }}''', log)
        return r[0][0] if r else None

    # --- jawab
    def jawab(self, pertanyaan):
        t0 = time.perf_counter()
        log, sumber = [], []
        k = niat(pertanyaan)
        slot = {}
        out = {'pertanyaan': pertanyaan, 'niat': k, 'uraian_niat': URAIAN.get(k, ''), 'slot': slot, 'sparql': log,
               'jawaban': [], 'sumber': sumber}
        if k is None:
            out['jawaban'] = ['Pertanyaan belum dikenali. Contoh bentuk pertanyaan ada di daftar contoh.']
            return self._akhir(out, t0)
        px = self.cari_peraturan(pertanyaan, log)
        x = px[0] if px else None
        if x is not None:
            slot['peraturan'] = str(x)
        mp = RX_PASAL.search(pertanyaan)
        ma = RX_AYAT.search(pertanyaan[mp.end():] if mp else pertanyaan)
        mb = RX_BAB.search(pertanyaan)
        mk = RX_KATA.search(pertanyaan)
        if mp:
            slot['pasal'] = mp.group(1)
        if ma and mp:
            slot['ayat'] = ma.group(1)
        if mb:
            slot['bab'] = mb.group(1).upper()
        if mk:
            slot['kata'] = (mk.group(1) or mk.group(2)).strip(' ?.,')
        if k in PERLU_X and x is None:
            out['jawaban'] = ['Peraturan belum dikenali atau tidak ada di graf. Sebutkan jenis, nomor, dan tahunnya, '
                              'misalnya "' + self.label(self.korpus[0]) + '".']
            return self._akhir(out, t0)
        if k in PERLU_PASAL and 'pasal' not in slot:
            out['jawaban'] = ['Sebutkan nomor Pasal, misalnya "Pasal 1".']
            return self._akhir(out, t0)
        getattr(self, 'j' + k)(out, x, slot, log, sumber)
        if not out['jawaban']:
            out['jawaban'] = ['Tidak ada data untuk pertanyaan ini di graf.']
            out['kosong'] = True
        return self._akhir(out, t0)

    def _akhir(self, out, t0):
        out['detik'] = round(time.perf_counter() - t0, 3)
        out['sumber'] = list(dict.fromkeys(out['sumber']))[:60]
        return out

    # Q1
    def jQ1(self, out, x, slot, log, sumber):
        for jud, kel, nom, th, ttg, luar in self.q(f'''SELECT ?judul ?kl ?nomor ?tahun ?tentang ?luar WHERE {{
  <{x}> a ?k . ?k rdfs:label ?kl . OPTIONAL {{ <{x}> odh:judul ?judul }} OPTIONAL {{ <{x}> odh:nomor ?nomor }}
  OPTIONAL {{ <{x}> odh:tahun ?tahun }} OPTIONAL {{ <{x}> odh:tentang ?tentang }} OPTIONAL {{ <{x}> odh:diLuarKorpus ?luar }} }}''', log):
            out['jawaban'] += [f'Judul: {jud or self.label(x)}', f'Jenis: {kel}', f'Nomor: {nom or "-"}', f'Tahun: {th or "-"}']
            if ttg:
                out['jawaban'].append(f'Tentang: {ttg}')
            if luar is not None and luar.toPython():
                out['jawaban'].append('Catatan: peraturan ini hanya dirujuk, naskahnya tidak ada di korpus.')
            sumber.append(str(x))
            break

    # Q2
    def jQ2(self, out, x, slot, log, sumber):
        filt = ''
        th = RX_TAHUN.findall(out['pertanyaan'])
        if th:
            filt += f' FILTER(?tahun IN ({", ".join(th)}))'
        kelas = [c for p, c, _ in JENIS if re.search(r'\b(?:' + p + r')\b', out['pertanyaan'], re.I)]
        if kelas:
            filt += ' VALUES ?k { ' + ' '.join('odh:' + c for c in dict.fromkeys(kelas)) + ' }'
        r = self.q(f'''SELECT ?kl ?tahun ?p ?l WHERE {{ ?p odh:idSumber ?id ; a ?k ; odh:tahun ?tahun ; rdfs:label ?l .
  ?k rdfs:label ?kl .{filt} }} ORDER BY ?kl ?tahun ?l''', log)
        per = defaultdict(list)
        for kl, tahun, p, l in r:
            per[(str(kl), int(tahun))].append(str(l))
            sumber.append(str(p))
        jenis = Counter()
        for (kl, _), daftar in per.items():
            jenis[kl] += len(daftar)
        out['jawaban'].append(f'Jumlah peraturan di korpus: {len(set(sumber))}')
        for kl in sorted(jenis):
            out['jawaban'].append(f'{kl} ({jenis[kl]}):')
            for (k2, tahun) in sorted(t for t in per if t[0] == kl):
                out['jawaban'].append(f'  {tahun}: ' + '; '.join(per[(k2, tahun)]))

    # Q3
    def jQ3(self, out, x, slot, log, sumber):
        r = self.q(f'''SELECT ?k (COUNT(DISTINCT ?u) AS ?n) WHERE {{ VALUES ?k {{ odh:Buku odh:Bab odh:Pasal odh:Ayat }}
  ?u a ?k ; odh:termasukPeraturan <{x}> . FILTER NOT EXISTS {{ ?u odh:dikutip true }} }} GROUP BY ?k''', log)
        n = {str(k)[len(NS_ODH):]: int(c) for k, c in r}
        out['jawaban'] = [f'{self.label(x)}: ' + ', '.join(f'{n.get(k, 0)} {k}' for k in ('Buku', 'Bab', 'Pasal', 'Ayat')
                                                          if k != 'Buku' or n.get(k)),
                          '(tidak termasuk pasal/ayat di dalam kutipan rumusan perubahan)']
        sumber.append(str(x))

    # Q4
    def jQ4(self, out, x, slot, log, sumber):
        r = self.q(f'''SELECT ?b ?nomor ?judul ?ub ?u WHERE {{ ?b a odh:Bab ; odh:termasukPeraturan <{x}> ; odh:nomor ?nomor .
  OPTIONAL {{ ?b odh:judulUnit ?judul }} OPTIONAL {{ ?b odh:urutan ?u }}
  OPTIONAL {{ ?b odh:bagianDari ?bk . ?bk a odh:Buku ; odh:urutan ?ub }}
  FILTER NOT EXISTS {{ ?b odh:dikutip true }} }} ORDER BY ?ub ?u''', log)
        for b, nomor, judul, _, _ in r:
            out['jawaban'].append(f'BAB {nomor}' + (f' - {judul}' if judul else ''))
            sumber.append(str(b))
        if not r:
            out['jawaban'] = [f'{self.label(x)} tidak dibagi ke dalam Bab.']

    # Q5
    def jQ5(self, out, x, slot, log, sumber):
        if 'bab' not in slot:
            out['jawaban'] = ['Sebutkan nomor Bab, misalnya "Bab I".']
            return
        r = self.q(f'''SELECT ?p ?nomor ?jb WHERE {{ ?b a odh:Bab ; odh:termasukPeraturan <{x}> ; odh:nomor {ls(slot['bab'])} .
  OPTIONAL {{ ?b odh:judulUnit ?jb }} ?p a odh:Pasal ; odh:bagianDari+ ?b ; odh:nomor ?nomor .
  FILTER NOT EXISTS {{ ?p odh:dikutip true }} }}''', log)
        if r:
            out['jawaban'].append(f'BAB {slot["bab"]}' + (f' {r[0][2]}' if r[0][2] else '') + f': {len(r)} pasal')
            out['jawaban'].append(', '.join('Pasal ' + str(n) for _, n, _ in sorted(r, key=lambda t: kunci_nomor(t[1]))))
            sumber += [str(p) for p, _, _ in r]

    # Q6 / Q7
    def jQ6(self, out, x, slot, log, sumber):
        p = self.cari_pasal(x, slot['pasal'], log)
        if p is None:
            return
        out['jawaban'] = [self.nama_unit(p)] + self.susun_teks(p, log)
        sumber.append(str(p))

    def jQ7(self, out, x, slot, log, sumber):
        if 'ayat' not in slot:
            return self.jQ6(out, x, slot, log, sumber)
        r = self.q(f'''SELECT ?a WHERE {{ ?p a odh:Pasal ; odh:termasukPeraturan <{x}> ; odh:nomor {ls(slot['pasal'])} .
  FILTER NOT EXISTS {{ ?p odh:dikutip true }} ?a a odh:Ayat ; odh:bagianDari ?p ; odh:nomor {ls(slot['ayat'])} . }}''', log)
        if r:
            a = r[0][0]
            out['jawaban'] = [self.nama_unit(a)] + self.susun_teks(a, log)
            sumber.append(str(a))

    # Q8
    def jQ8(self, out, x, slot, log, sumber):
        if not slot.get('kata'):
            out['jawaban'] = ['Sebutkan katanya dalam tanda kutip, misalnya kata "pendidikan".']
            return
        batas = f'?u odh:termasukPeraturan <{x}> .' if x is not None else ''
        r = self.q(f'''SELECT ?u WHERE {{ ?u odh:teks ?t . {batas}
  FILTER(CONTAINS(LCASE(STR(?t)), {lit(slot['kata'].lower())})) }}''', log)
        pasal = {}
        for (u,) in r:
            p = self.pasal_induk(u) or u
            pasal.setdefault(p, 0)
            pasal[p] += 1
        urut = sorted(pasal, key=lambda p: (str(self.g.value(p, ODH('termasukPeraturan'))), kunci_nomor(self.g.value(p, ODH('nomor')))))
        out['jawaban'].append(f'Kata "{slot["kata"]}" ditemukan di {len(r)} unit teks, dalam {len(pasal)} pasal/unit:')
        out['jawaban'] += [self.nama_unit(p) for p in urut[:50]]
        if len(urut) > 50:
            out['jawaban'].append(f'... dan {len(urut) - 50} lainnya')
        sumber += [str(p) for p in urut]

    # Q9 / Q10
    def _butir(self, out, x, kelas, wadah, log, sumber):
        r = self.q(f'''SELECT ?b ?lbl ?teks ?ur WHERE {{ ?b a odh:{kelas} ; odh:termasukPeraturan <{x}> ; odh:teks ?teks .
  OPTIONAL {{ ?b rdfs:label ?lbl }} OPTIONAL {{ ?b odh:urutan ?ur }} FILTER NOT EXISTS {{ ?b odh:dikutip true }} }} ORDER BY ?ur''', log)
        for b, lbl, teks, _ in r:
            out['jawaban'].append(f'{lbl or ""} {teks}'.strip())
            sumber.append(str(b))
        if not r:
            for w, teks in self.q(f'''SELECT ?w ?teks WHERE {{ ?w a odh:{wadah} ; odh:termasukPeraturan <{x}> ; odh:teks ?teks . }}''', log):
                out['jawaban'].append(str(teks))
                sumber.append(str(w))

    def jQ9(self, out, x, slot, log, sumber):
        self._butir(out, x, 'ButirKonsiderans', 'Konsiderans', log, sumber)

    def jQ10(self, out, x, slot, log, sumber):
        self._butir(out, x, 'ButirDasarHukum', 'DasarHukum', log, sumber)
        r = self.q(f'SELECT ?d ?l WHERE {{ <{x}> odh:berdasarkan ?d . OPTIONAL {{ ?d rdfs:label ?l }} }} ORDER BY ?l', log)
        if r:
            out['jawaban'].append('Peraturan dasar hukum (odh:berdasarkan): ' + '; '.join(str(l or d) for d, l in r))

    # Q11
    def jQ11(self, out, x, slot, log, sumber):
        r = self.q(f'SELECT ?p ?l WHERE {{ ?p odh:berdasarkan <{x}> ; rdfs:label ?l . }} ORDER BY ?l', log)
        if r:
            out['jawaban'].append(f'{len(r)} peraturan memakai {self.label(x)} sebagai dasar hukum:')
            out['jawaban'] += [str(l) for _, l in r]
            sumber += [str(p) for p, _ in r]

    # Q12 / Q13
    def jQ12(self, out, x, slot, log, sumber):
        p = self.cari_pasal(x, slot['pasal'], log)
        if p is None:
            return
        r = self.q(f'''SELECT DISTINCT ?jenis ?t WHERE {{ ?u odh:bagianDari* <{p}> .
  {{ ?u odh:merujuk ?t BIND("unit" AS ?jenis) }} UNION {{ ?u odh:merujukPeraturan ?t BIND("peraturan" AS ?jenis) }}
  UNION {{ ?u odh:teksRujukan ?t BIND("tak terselesaikan" AS ?jenis) }} }}''', log)
        unit = sorted({t for j, t in r if str(j) == 'unit'}, key=str)
        per = sorted({t for j, t in r if str(j) == 'peraturan'}, key=str)
        tak = sorted({str(t) for j, t in r if str(j) == 'tak terselesaikan'})
        if unit:
            out['jawaban'].append(f'{self.nama_unit(p)} merujuk ke {len(unit)} unit:')
            out['jawaban'] += ['  ' + self.nama_unit(t) for t in unit]
        if per:
            out['jawaban'].append('Peraturan yang disebut: ' + '; '.join(self.label(t) for t in per))
        if tak:
            out['jawaban'].append('Rujukan yang tidak dapat diselesaikan ke unit: ' + '; '.join(tak))
        if out['jawaban'] == []:
            out['jawaban'] = [f'{self.nama_unit(p)} tidak merujuk ke pasal lain.']
        sumber += [str(p)] + [str(t) for t in unit]

    def jQ13(self, out, x, slot, log, sumber):
        p = self.cari_pasal(x, slot['pasal'], log)
        if p is None:
            return
        r = self.q(f'''SELECT DISTINCT ?u WHERE {{ ?u odh:merujuk ?t . ?t odh:bagianDari* <{p}> .
  FILTER NOT EXISTS {{ ?u odh:bagianDari* <{p}> }} }}''', log)
        asal = {}
        for (u,) in r:
            asal.setdefault(self.pasal_induk(u) or u, u)
        if asal:
            out['jawaban'].append(f'{len(asal)} pasal/unit merujuk ke {self.nama_unit(p)}:')
            out['jawaban'] += ['  ' + self.nama_unit(u) for u in sorted(asal.values(), key=lambda u: (
                str(self.g.value(u, ODH('termasukPeraturan'))), kunci_nomor(self.g.value(self.pasal_induk(u) or u, ODH('nomor')))))]
            sumber += [str(u) for u in asal.values()]
        else:
            out['jawaban'] = [f'Tidak ada pasal lain yang merujuk ke {self.nama_unit(p)}.']

    # Q14
    def jQ14(self, out, x, slot, log, sumber):
        r = self.q(f'''SELECT ?r ?l ?luar (COUNT(DISTINCT ?u) AS ?n) WHERE {{ ?u odh:termasukPeraturan <{x}> ; odh:merujukPeraturan ?r .
  FILTER(?r != <{x}>) OPTIONAL {{ ?r rdfs:label ?l }} OPTIONAL {{ ?r odh:diLuarKorpus ?luar }} }} GROUP BY ?r ?l ?luar ORDER BY DESC(?n) ?l''', log)
        if r:
            out['jawaban'].append(f'{self.label(x)} merujuk {len(r)} peraturan lain:')
            for rr, l, luar, n in r:
                out['jawaban'].append(f'  {l or rr} ({n} unit){" - di luar korpus" if luar is not None and luar.toPython() else ""}')
                sumber.append(str(rr))

    # Q15 / Q16
    def _relasi(self, out, x, prop, ketentuan, kata, log, sumber):
        r = self.q(f'''SELECT ?arah ?p ?l WHERE {{
  {{ <{x}> odh:{prop} ?p BIND("{kata[0]}" AS ?arah) }} UNION {{ ?p odh:{prop} <{x}> BIND("{kata[1]}" AS ?arah) }}
  OPTIONAL {{ ?p rdfs:label ?l }} }} ORDER BY ?arah ?l''', log)
        for arah, p, l in r:
            out['jawaban'].append(f'{self.label(x)} {arah} {l or p}')
            sumber.append(str(p))
        for (u,) in self.q(f'SELECT ?u WHERE {{ <{x}> odh:{ketentuan} ?u }}', log):
            out['jawaban'].append(f'Ketentuan sumber: {self.nama_unit(u)}')
            sumber.append(str(u))

    def jQ15(self, out, x, slot, log, sumber):
        self._relasi(out, x, 'mencabut', 'ketentuanPencabutan', ('mencabut', 'dicabut oleh'), log, sumber)

    def jQ16(self, out, x, slot, log, sumber):
        self._relasi(out, x, 'mengubah', 'ketentuanPerubahan', ('mengubah', 'diubah oleh'), log, sumber)

    # Q17-Q19
    def _peristiwa(self, x, kelas, log):
        return self.q(f'''SELECT ?e ?lbl ?tgl ?tempat ?jab ?nama ?cara ?src WHERE {{ <{x}> odh:memilikiPeristiwa ?e . ?e a odh:{kelas} .
  OPTIONAL {{ ?e rdfs:label ?lbl }} OPTIONAL {{ ?e odh:tanggal ?tgl }} OPTIONAL {{ ?e odh:tempat ?tempat }}
  OPTIONAL {{ ?e odh:jabatanPejabat ?jab }} OPTIONAL {{ ?e odh:namaPejabat ?nama }} OPTIONAL {{ ?e odh:caraMulaiBerlaku ?cara }}
  OPTIONAL {{ ?e odh:bersumberDari ?src }} }}''', log)

    def jQ17(self, out, x, slot, log, sumber):
        for e, lbl, tgl, _, _, _, cara, src in self._peristiwa(x, 'PeristiwaMulaiBerlaku', log):
            out['jawaban'].append(f'{self.label(x)} mulai berlaku ' + (f'pada {tgl}' if tgl else '(tanggal tidak dapat ditentukan dari naskah)')
                                  + (f' ({cara})' if cara else ''))
            if src is not None:
                out['jawaban'].append(f'Ketentuan sumber: {self.nama_unit(src)}')
                sumber.append(str(src))
            sumber.append(str(e))

    def _blok(self, out, x, kelas, log, sumber):
        for e, lbl, tgl, tempat, jab, nama, _, _ in self._peristiwa(x, kelas, log):
            out['jawaban'] += [f'{lbl or kelas} di {tempat or "-"} pada tanggal {tgl or "-"}', f'Oleh: {jab or "-"}, {nama or "-"}']
            sumber.append(str(e))

    def jQ18(self, out, x, slot, log, sumber):
        self._blok(out, x, 'PeristiwaPenetapan', log, sumber)

    def jQ19(self, out, x, slot, log, sumber):
        self._blok(out, x, 'PeristiwaPengundangan', log, sumber)

    # Q20
    def jQ20(self, out, x, slot, log, sumber):
        for pn, kl, lbl, th, no in self.q(f'''SELECT ?pn ?kl ?lbl ?th ?no WHERE {{ <{x}> odh:ditempatkanDalam ?pn . ?pn a ?k . ?k rdfs:label ?kl .
  OPTIONAL {{ ?pn rdfs:label ?lbl }} OPTIONAL {{ ?pn odh:tahunPenempatan ?th }} OPTIONAL {{ ?pn odh:nomorPenempatan ?no }} }} ORDER BY ?kl''', log):
            out['jawaban'].append(f'{kl}: {lbl}' + (f' (tahun {th}' if th else ' (') + (f', nomor {no})' if no else ')'))
            sumber.append(str(pn))

    # Q21 / Q22
    def jQ21(self, out, x, slot, log, sumber):
        p = self.cari_pasal(x, slot['pasal'], log)
        if p is None:
            return
        for (pj,) in self.q(f'SELECT DISTINCT ?pj WHERE {{ ?pj a odh:PenjelasanPasal ; odh:menjelaskan <{p}> . }}', log):
            out['jawaban'] += [self.nama_unit(pj)] + self.susun_teks(pj, log)
            sumber.append(str(pj))

    def jQ22(self, out, x, slot, log, sumber):
        for (u,) in self.q(f'SELECT ?u WHERE {{ ?u a odh:PenjelasanUmum ; odh:termasukPeraturan <{x}> . }}', log):
            out['jawaban'] += self.susun_teks(u, log)
            sumber.append(str(u))


# ------------------------------------------------------------------ uji mandiri: pertanyaan dibangkitkan dari graf
def singkatan(label):
    """Bentuk singkat yang lazim ditulis pengguna: 'UU 12/2011', 'Perda Kota <nama kota> 3/2020'."""
    m = re.match(r'^(.*?)\s+Nomor\s+(\S+(?:\s+(?:PRPS|PNPS))?)\s+Tahun\s+(\d{4})$', label)
    if not m:
        return None
    jenis = m.group(1)
    for panjang, pendek in (('Peraturan Pemerintah Pengganti Undang-Undang', 'Perppu'), ('Undang-Undang', 'UU'),
                            ('Peraturan Pemerintah', 'PP'), ('Peraturan Presiden', 'Perpres'), ('Peraturan Mahkamah Agung', 'Perma'),
                            ('Peraturan Daerah', 'Perda')):
        if jenis.startswith(panjang):
            return f'{pendek}{jenis[len(panjang):]} {m.group(2)}/{m.group(3)}'
    return None


def bangkitkan(bot):
    """Pertanyaan uji per dokumen korpus untuk setiap Q yang datanya ada; slot diambil dari graf."""
    g, log = bot.g, []
    soal = [('Q2', 'Peraturan apa saja yang ada per jenis dan tahun?', None, {})]
    for x in bot.korpus:
        X = bot.label(x)
        harap = {'peraturan': str(x)}
        soal.append(('Q1', f'Apa judul, jenis, nomor, dan tahun {X}?', x, harap))
        s = singkatan(X)
        if s:
            soal.append(('Q1', f'Apa judul {s}?', x, harap))
        soal.append(('Q3', f'Berapa jumlah Bab, Pasal, dan Ayat di {X}?', x, harap))
        bab = bot.q(f'SELECT ?n WHERE {{ ?b a odh:Bab ; odh:termasukPeraturan <{x}> ; odh:nomor ?n ; odh:urutan ?u . '
                    f'FILTER NOT EXISTS {{ ?b odh:dikutip true }} }} ORDER BY ?u LIMIT 1', log)
        if bab:
            soal.append(('Q4', f'Apa saja Bab di {X} beserta judulnya?', x, harap))
            soal.append(('Q5', f'Pasal apa saja di Bab {bab[0][0]} {X}?', x, dict(harap, bab=str(bab[0][0]).upper())))
        psl = sorted(bot.q(f'''SELECT ?p ?n WHERE {{ ?p a odh:Pasal ; odh:termasukPeraturan <{x}> ; odh:nomor ?n .
  FILTER NOT EXISTS {{ ?p odh:dikutip true }} }}''', log), key=lambda t: kunci_nomor(t[1]))
        if psl:
            n = str(psl[0][1])
            soal.append(('Q6', f'Apa bunyi Pasal {n} {X}?', x, dict(harap, pasal=n)))
        ay = bot.q(f'''SELECT ?np ?na WHERE {{ ?p a odh:Pasal ; odh:termasukPeraturan <{x}> ; odh:nomor ?np .
  FILTER NOT EXISTS {{ ?p odh:dikutip true }} ?a a odh:Ayat ; odh:bagianDari ?p ; odh:nomor ?na . }}''', log)
        if ay:
            np_, na = min(((str(a), str(b)) for a, b in ay), key=lambda t: (kunci_nomor(t[0]), kunci_nomor(t[1])))
            soal.append(('Q7', f'Apa bunyi Pasal {np_} ayat ({na}) {X}?', x, dict(harap, pasal=np_, ayat=na)))
        ttg = g.value(x, ODH('tentang'))
        kata = next((w for w in re.findall(r'[A-Za-z]{6,}', str(ttg or '')) if w.lower() not in ('tentang', 'perubahan', 'atas')), None)
        if kata:
            soal.append(('Q8', f'Pasal mana yang memuat kata "{kata.lower()}" di {X}?', x, dict(harap, kata=kata.lower())))
        for kode, kelas, teks in (('Q9', 'ButirKonsiderans', 'Apa pertimbangan (Menimbang) {X}?'),
                                  ('Q10', 'ButirDasarHukum', 'Apa dasar hukum (Mengingat) {X}?')):
            if bot.q(f'ASK {{ ?b a odh:{kelas} ; odh:termasukPeraturan <{x}> }}', log)[0]:
                soal.append((kode, teks.format(X=X), x, harap))
        if bot.q(f'ASK {{ ?p odh:berdasarkan <{x}> }}', log)[0]:
            soal.append(('Q11', f'Peraturan mana yang memakai {X} sebagai dasar hukum?', x, harap))
        keluar = bot.q(f'''SELECT ?n WHERE {{ ?p a odh:Pasal ; odh:termasukPeraturan <{x}> ; odh:nomor ?n .
  FILTER NOT EXISTS {{ ?p odh:dikutip true }} ?u odh:bagianDari* ?p ; odh:merujuk ?t . }} LIMIT 1''', log)
        if keluar:
            soal.append(('Q12', f'Pasal {keluar[0][0]} {X} merujuk ke pasal mana saja?', x, dict(harap, pasal=str(keluar[0][0]))))
        masuk = bot.q(f'''SELECT ?n WHERE {{ ?p a odh:Pasal ; odh:termasukPeraturan <{x}> ; odh:nomor ?n .
  FILTER NOT EXISTS {{ ?p odh:dikutip true }} ?t odh:bagianDari* ?p . ?u odh:merujuk ?t .
  FILTER NOT EXISTS {{ ?u odh:bagianDari* ?p }} }} LIMIT 1''', log)
        if masuk:
            soal.append(('Q13', f'Pasal mana yang merujuk ke Pasal {masuk[0][0]} {X}?', x, dict(harap, pasal=str(masuk[0][0]))))
        if bot.q(f'ASK {{ ?u odh:termasukPeraturan <{x}> ; odh:merujukPeraturan ?r . FILTER(?r != <{x}>) }}', log)[0]:
            soal.append(('Q14', f'Peraturan lain apa saja yang dirujuk oleh {X}?', x, harap))
        if bot.q(f'ASK {{ {{ <{x}> odh:mencabut ?p }} UNION {{ ?p odh:mencabut <{x}> }} }}', log)[0]:
            soal.append(('Q15', f'Peraturan apa yang dicabut oleh {X}, atau yang mencabut {X}?', x, harap))
        if bot.q(f'ASK {{ {{ <{x}> odh:mengubah ?p }} UNION {{ ?p odh:mengubah <{x}> }} }}', log)[0]:
            soal.append(('Q16', f'Peraturan apa yang diubah oleh {X}, atau yang mengubah {X}?', x, harap))
        for kode, kelas, teks in (('Q17', 'PeristiwaMulaiBerlaku', 'Kapan {X} mulai berlaku?'),
                                  ('Q18', 'PeristiwaPenetapan', 'Kapan, di mana, dan oleh siapa {X} ditetapkan?'),
                                  ('Q19', 'PeristiwaPengundangan', 'Kapan dan oleh siapa {X} diundangkan?')):
            if bot.q(f'ASK {{ <{x}> odh:memilikiPeristiwa ?e . ?e a odh:{kelas} }}', log)[0]:
                soal.append((kode, teks.format(X=X), x, harap))
        if bot.q(f'ASK {{ <{x}> odh:ditempatkanDalam ?p }}', log)[0]:
            soal.append(('Q20', f'Di Lembaran Negara/Daerah mana {X} ditempatkan?', x, harap))
        pj = sorted(bot.q(f'''SELECT ?n WHERE {{ ?p a odh:Pasal ; odh:termasukPeraturan <{x}> ; odh:nomor ?n .
  FILTER NOT EXISTS {{ ?p odh:dikutip true }} ?pj a odh:PenjelasanPasal ; odh:menjelaskan ?p . }}''', log), key=lambda t: kunci_nomor(t[0]))
        if pj:
            soal.append(('Q21', f'Apa penjelasan Pasal {pj[0][0]} {X}?', x, dict(harap, pasal=str(pj[0][0]))))
        if bot.q(f'ASK {{ ?u a odh:PenjelasanUmum ; odh:termasukPeraturan <{x}> }}', log)[0]:
            soal.append(('Q22', f'Apa penjelasan umum {X}?', x, harap))
    return soal


class Harapan:
    """Nilai yang seharusnya muncul di jawaban, diambil langsung dari triple lewat API rdflib (tanpa SPARQL),
    sebagai pembanding jalur kueri chatbot."""

    def __init__(self, bot):
        self.bot, self.g = bot, bot.g
        self.anak = defaultdict(list)
        for u, i in self.g.subject_objects(ODH('bagianDari')):
            self.anak[i].append(u)

    def v(self, s, p):
        return self.g.value(s, ODH(p))

    def cuplik(self, t, n=40):
        return str(t).replace('\n', ' ')[:n] if t is not None else None

    def unit(self, x, kelas):
        return [u for u in self.g.subjects(ODH('termasukPeraturan'), x)
                if (u, RDF.type, ODH(kelas)) in self.g and (u, ODH('dikutip'), Literal(True)) not in self.g]

    def turunan(self, u):
        out, antre = [], [u]
        while antre:
            for a in self.anak[antre.pop()]:
                out.append(a)
                antre.append(a)
        return out

    def pertama(self, daftar):
        return min(daftar, key=lambda u: (int(self.v(u, 'urutan') or 0), str(u))) if daftar else None

    def teks_awal(self, u):
        if self.v(u, 'teks') is not None:
            return self.cuplik(self.v(u, 'teks'))
        a = self.pertama(self.anak[u])
        return self.teks_awal(a) if a is not None else None

    def pasal(self, x, nomor):
        return next((p for p in self.unit(x, 'Pasal') if str(self.v(p, 'nomor')) == nomor), None)

    def peristiwa(self, x, kelas):
        return next((e for e in self.g.objects(x, ODH('memilikiPeristiwa')) if (e, RDF.type, ODH(kelas)) in self.g), None)

    def label_lain(self, pasangan):
        return next((self.bot.label(p) for p in sorted(pasangan, key=str) if self.g.value(p, RDFS.label) is not None), None)

    def untuk(self, kode, x, h):
        g, b = self.g, self.bot
        if kode == 'Q1':
            return [str(self.v(x, 'tahun')), str(self.v(x, 'nomor'))]
        if kode == 'Q2':
            return [f'Jumlah peraturan di korpus: {len(b.korpus)}']
        if kode == 'Q3':
            return [f'{len(self.unit(x, "Pasal"))} Pasal', f'{len(self.unit(x, "Ayat"))} Ayat']
        if kode == 'Q4':
            bab = self.pertama(self.unit(x, 'Bab'))
            return [str(self.v(bab, 'judulUnit') or f'BAB {self.v(bab, "nomor")}')]
        if kode == 'Q5':
            bab = next(u for u in self.unit(x, 'Bab') if str(self.v(u, 'nomor')).upper() == h['bab'])
            n = {str(self.v(p, 'nomor')) for p in self.turunan(bab) if (p, RDF.type, ODH('Pasal')) in g
                 and (p, ODH('dikutip'), Literal(True)) not in g}
            return [f'{len(n)} pasal']
        if kode in ('Q6', 'Q12', 'Q13', 'Q21'):
            p = self.pasal(x, h['pasal'])
            if kode == 'Q6':
                return [self.teks_awal(p)]
            if kode == 'Q12':
                t = {o for u in [p] + self.turunan(p) for o in g.objects(u, ODH('merujuk'))}
                return [f'merujuk ke {len(t)} unit']
            if kode == 'Q13':
                dalam = set([p] + self.turunan(p))
                asal = {b.pasal_induk(u) or u for t in dalam for u in g.subjects(ODH('merujuk'), t) if u not in dalam}
                return [f'{len(asal)} pasal/unit merujuk']
            pj = next(g.subjects(ODH('menjelaskan'), p))
            return [self.teks_awal(pj)]
        if kode == 'Q7':
            p = self.pasal(x, h['pasal'])
            a = next(u for u in self.anak[p] if (u, RDF.type, ODH('Ayat')) in g and str(self.v(u, 'nomor')) == h['ayat'])
            return [self.teks_awal(a)]
        if kode == 'Q8':
            n = sum(1 for u, t in g.subject_objects(ODH('teks'))
                    if (u, ODH('termasukPeraturan'), x) in g and h['kata'] in str(t).lower())
            return [f'di {n} unit teks']
        if kode in ('Q9', 'Q10'):
            return [self.teks_awal(self.pertama(self.unit(x, 'ButirKonsiderans' if kode == 'Q9' else 'ButirDasarHukum')))]
        if kode == 'Q11':
            return [self.label_lain(g.subjects(ODH('berdasarkan'), x))]
        if kode == 'Q14':
            return [self.label_lain({r for u in g.subjects(ODH('termasukPeraturan'), x)
                                     for r in g.objects(u, ODH('merujukPeraturan')) if r != x})]
        if kode in ('Q15', 'Q16'):
            prop = ODH('mencabut' if kode == 'Q15' else 'mengubah')
            return [self.label_lain(set(g.objects(x, prop)) | set(g.subjects(prop, x)))]
        if kode == 'Q17':
            t = self.v(self.peristiwa(x, 'PeristiwaMulaiBerlaku'), 'tanggal')
            return [str(t) if t is not None else 'tidak dapat ditentukan']
        if kode in ('Q18', 'Q19'):
            e = self.peristiwa(x, 'PeristiwaPenetapan' if kode == 'Q18' else 'PeristiwaPengundangan')
            return [str(self.v(e, 'namaPejabat') or self.v(e, 'tanggal') or '-')]
        if kode == 'Q20':
            return [str(self.v(pn, 'nomorPenempatan')) for pn in g.objects(x, ODH('ditempatkanDalam'))
                    if self.v(pn, 'nomorPenempatan') is not None][:1]
        if kode == 'Q22':
            return [self.teks_awal(next(iter(self.unit(x, 'PenjelasanUmum'))))]
        return []


def uji(bot, folder):
    soal = bangkitkan(bot)
    hr = Harapan(bot)
    baris, per_q = [], defaultdict(Counter)
    for kode, teks, x, harap in soal:
        j = bot.jawab(teks)
        niat_ok = j['niat'] == kode
        slot_ok = all(j['slot'].get(k) == v for k, v in harap.items())
        berjawab = not j.get('kosong') and bool(j['jawaban']) and not j['jawaban'][0].startswith(('Peraturan belum', 'Sebutkan', 'Pertanyaan belum'))
        cek = [c for c in hr.untuk(kode, x, harap) if c]
        gabung = '\n'.join(j['jawaban'])
        isi_ok = bool(cek) and all(c in gabung for c in cek)
        lolos = niat_ok and slot_ok and berjawab and isi_ok
        per_q[kode].update(soal=1, niat_benar=int(niat_ok), slot_benar=int(slot_ok), berjawab=int(berjawab), isi_benar=int(isi_ok),
                           lolos=int(lolos))
        per_q[kode]['detik_ms'] += int(j['detik'] * 1000)
        baris.append({'q': kode, 'pertanyaan': teks, 'niat': j['niat'], 'niat_benar': niat_ok, 'slot_benar': slot_ok,
                      'berjawab': berjawab, 'isi_benar': isi_ok, 'nilai_harapan': ' || '.join(cek),
                      'baris_jawaban': len(j['jawaban']), 'jumlah_sumber': len(j['sumber']),
                      'jumlah_kueri': len(j['sparql']), 'detik': j['detik'], 'slot': json.dumps(j['slot'], ensure_ascii=False),
                      'jawaban_awal': ' | '.join(j['jawaban'][:3])[:300]})
    folder.mkdir(parents=True, exist_ok=False)
    with open(folder / 'uji_pertanyaan.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(baris[0]))
        w.writeheader()
        w.writerows(baris)
    teks = ['# Uji mandiri chatbot SPARQL', '', f'Graf: `{bot.run}` ({len(bot.g)} triple termasuk kosakata); '
            f'dokumen korpus: {len(bot.korpus)}; pertanyaan uji: {len(soal)}', '',
            'Pertanyaan dibangkitkan dari isi graf (dokumen, nomor Pasal/ayat/Bab, kata dari judul) untuk setiap Q yang datanya ada; '
            'yang diuji adalah pengenalan niat, pengisian slot, keberhasilan kueri mengembalikan jawaban, dan isi jawaban: '
            'jawaban harus memuat nilai harapan yang diambil langsung dari triple lewat API rdflib (tanpa SPARQL).', '',
            '| Q | Uraian | Soal | Niat benar | Slot benar | Berjawab | Isi benar | Lolos | Rata-rata ms |', '|---|---|---|---|---|---|---|---|---|']
    tot = Counter()
    for kode in sorted(per_q, key=lambda k: int(k[1:])):
        c = per_q[kode]
        tot.update({k: v for k, v in c.items()})
        teks.append(f"| {kode} | {URAIAN[kode]} | {c['soal']} | {c['niat_benar']} | {c['slot_benar']} | {c['berjawab']} | {c['isi_benar']} | {c['lolos']} | "
                    f"{c['detik_ms'] // max(c['soal'], 1)} |")
    teks.append(f"| Total | | {tot['soal']} | {tot['niat_benar']} | {tot['slot_benar']} | {tot['berjawab']} | {tot['isi_benar']} | {tot['lolos']} | "
                f"{tot['detik_ms'] // max(tot['soal'], 1)} |")
    gagal = [b for b in baris if not (b['niat_benar'] and b['slot_benar'] and b['berjawab'] and b['isi_benar'])]
    if gagal:
        teks += ['', '## Pertanyaan yang belum lolos', ''] + [f"- {b['q']}: {b['pertanyaan']} -> niat {b['niat']}, slot {b['slot']}, "
                                                              f"harapan: {b['nilai_harapan'][:80]}; jawaban: {b['jawaban_awal'][:150]}" for b in gagal]
    (folder / 'ringkasan_uji.md').write_text('\n'.join(teks) + '\n', encoding='utf-8')
    print('\n'.join(teks))
    return per_q


# ------------------------------------------------------------------ halaman web localhost
HALAMAN = '''<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8"><title>Tanya peraturan (SPARQL)</title>
<style>
body{font-family:system-ui,Segoe UI,Arial,sans-serif;max-width:980px;margin:24px auto;padding:0 16px;color:#1d2433}
h1{font-size:20px;margin:0 0 4px} p.k{color:#5a6372;margin:0 0 16px;font-size:14px}
form{display:flex;gap:8px} input{flex:1;padding:9px 10px;font-size:15px;border:1px solid #b8c0cc;border-radius:6px}
button{padding:9px 16px;font-size:15px;border:0;border-radius:6px;background:#1f4e8c;color:#fff;cursor:pointer}
details{margin:12px 0} summary{cursor:pointer;font-size:14px;color:#1f4e8c}
ul.c{font-size:13px;columns:2;padding-left:18px} ul.c li{cursor:pointer;margin:2px 0} ul.c li:hover{text-decoration:underline}
.kotak{border:1px solid #d6dbe3;border-radius:8px;padding:12px 14px;margin-top:14px}
.meta{font-size:13px;color:#5a6372} pre{white-space:pre-wrap;font-size:12.5px;background:#f4f6f9;padding:10px;border-radius:6px}
.jaw div{margin:2px 0;white-space:pre-wrap;font-size:14.5px}
</style></head><body>
<h1>Tanya peraturan</h1>
<p class="k">Pertanyaan dikenali dengan pola, lalu dijawab dengan kueri SPARQL atas graf RDF hasil ekstraksi (<span id="n"></span>).</p>
<form id="f"><input id="q" autocomplete="off" placeholder="Contoh: Apa bunyi Pasal 1 ayat (1) ...?"><button>Tanya</button></form>
<details><summary>Contoh pertanyaan Q1-Q22</summary><ul class="c" id="contoh"></ul></details>
<div id="hasil"></div>
<script>
const esc=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
fetch('/info').then(r=>r.json()).then(d=>{document.getElementById('n').textContent=d.graf;
 const ul=document.getElementById('contoh');d.contoh.forEach(c=>{const li=document.createElement('li');li.textContent=c[0]+': '+c[1];
 li.onclick=()=>{document.getElementById('q').value=c[1];tanya();};ul.appendChild(li);});});
function tanya(){const q=document.getElementById('q').value.trim();if(!q)return;
 fetch('/tanya',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({q})}).then(r=>r.json()).then(j=>{
 document.getElementById('hasil').innerHTML='<div class="kotak"><div class="meta">Niat: '+esc(j.niat||'-')+' '+esc(j.uraian_niat)+
 ' &middot; slot: '+esc(JSON.stringify(j.slot))+' &middot; '+j.detik+' detik</div><div class="jaw">'+j.jawaban.map(b=>'<div>'+esc(b)+'</div>').join('')+
 '</div><details><summary>Kueri SPARQL ('+j.sparql.length+')</summary><pre>'+esc(j.sparql.join('\\n\\n'))+'</pre></details>'+
 '<details><summary>IRI sumber ('+j.sumber.length+')</summary><pre>'+esc(j.sumber.join('\\n'))+'</pre></details></div>';});}
document.getElementById('f').onsubmit=e=>{e.preventDefault();tanya();};
</script></body></html>'''


def layani(bot, port):
    from flask import Flask, request, jsonify
    app = Flask(__name__)
    contoh = {}
    for kode, teks, _, _ in bangkitkan(bot):
        contoh.setdefault(kode, teks)
    contoh = sorted(contoh.items(), key=lambda kv: int(kv[0][1:]))

    @app.get('/')
    def utama():
        return HALAMAN

    @app.get('/info')
    def info():
        return jsonify(graf=f'{len(bot.korpus)} peraturan, {len(bot.g)} triple', contoh=contoh)

    @app.post('/tanya')
    def tanya():
        q = (request.get_json(silent=True) or {}).get('q', '')[:500]
        return jsonify(bot.jawab(q))

    print(f'Chatbot siap di http://127.0.0.1:{port}/  (graf: {bot.run})')
    app.run(host='127.0.0.1', port=port, debug=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', help='folder run ekstraksi (berisi gabungan.ttl); bawaan: run terbaru')
    ap.add_argument('--layani', action='store_true')
    ap.add_argument('--uji', action='store_true')
    ap.add_argument('--port', type=int, default=5000)
    ap.add_argument('--keluaran')
    ap.add_argument('--tanya')
    a = ap.parse_args()
    run = Path(a.run) if a.run else run_terakhir(HASIL_EKSTRAKSI)
    t = time.perf_counter()
    bot = Chatbot(run)
    print(f'graf dimuat: {len(bot.g)} triple, {len(bot.korpus)} dokumen, {time.perf_counter() - t:.1f} detik')
    if a.tanya:
        print(json.dumps(bot.jawab(a.tanya), ensure_ascii=False, indent=1))
    if a.uji:
        uji(bot, Path(a.keluaran) if a.keluaran else HASIL_CHATBOT / cap_waktu())
    if a.layani:
        layani(bot, a.port)


if __name__ == '__main__':
    main()
