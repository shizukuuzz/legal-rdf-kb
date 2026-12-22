"""Tahap 2: GT MD -> triple RDF (Turtle) per dokumen dan gabungan, berbasis aturan (tanpa LLM, tanpa API).

Alur: urai semua MD (parser_md) -> beri IRI tiap unit -> indeks korpus -> per dokumen: triple unit, identitas,
peristiwa, penempatan, rujukan (rujukan.py), relasi (berdasarkan, mengubah, mencabut, mulai berlaku), penjelasan.
Keluaran ditulis ke folder run baru `02_ekstraksi/hasil/<waktu>/`; run lama tidak ditimpa.
"""
import csv
import datetime
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rdflib import Graph, Literal, Namespace, URIRef  # noqa: E402
from rdflib.namespace import RDF, RDFS, XSD  # noqa: E402

from konfigurasi import MASUKAN_MD, HASIL_EKSTRAKSI, NS_ODH, NS_DATA, cap_waktu  # noqa: E402
from parser_md import urai_dokumen  # noqa: E402
from pola import (slug, rapat, slug_peraturan, rujukan_peraturan, NAMA_JENIS, KODE_KE_KELAS, tanggal_dari,  # noqa: E402
                  RX_PENCABUTAN, RX_PENCABUTAN_LAMA, RX_MENCABUT_AKTIF, RX_TETAP_BERLAKU, RX_MULAI_BERLAKU,
                  RX_MULAI_BERLAKU_LAMA, RX_SELANG, RX_PERUBAHAN_LAMA, RX_RIWAYAT_UBAH)
import ragam  # noqa: E402
import rujukan as rj  # noqa: E402

ODH = Namespace(NS_ODH)

AWALAN = {'Buku': 'buku', 'Bab': 'bab', 'Bagian': 'bagian', 'Paragraf': 'paragraf', 'Pasal': 'pasal', 'Ayat': 'ayat',
          'Rincian': 'rincian', 'BagianKhusus': 'bagian-khusus', 'KutipanPerubahan': 'kutipan', 'ButirKonsiderans': 'butir',
          'ButirDasarHukum': 'butir', 'PenjelasanPasal': 'pasal'}
TETAP = {'Konsiderans': 'konsiderans', 'DasarHukum': 'dasar-hukum', 'FrasaPembuka': 'frasa-pembuka',
         'JabatanPembentuk': 'jabatan-pembentuk', 'Persetujuan': 'persetujuan', 'Memutuskan': 'memutuskan',
         'Menetapkan': 'menetapkan', 'RumusanPenutup': 'rumusan', 'Autentikasi': 'autentikasi', 'JudulPenjelasan': 'judul',
         'PenjelasanUmum': 'umum', 'PenjelasanPasalDemiPasal': 'pasal-demi-pasal', 'PenjelasanLain': 'lain'}
ZONA = {'Pembukaan': 'pembukaan', 'BatangTubuh': 'batang-tubuh', 'Penutup': 'penutup', 'Penjelasan': 'penjelasan',
        'Lampiran': 'lampiran'}
DATAR = {'Pasal', 'Bab', 'Buku', 'BagianKhusus'}      # unit batang tubuh (bukan kutipan) ber-IRI langsung di bawah dokumen
PEMBAWA_RINCIAN = ('Rincian', 'ButirKonsiderans', 'ButirDasarHukum')


# ------------------------------------------------------------------ IRI dan indeks
def segmen(n, urut):
    j = n['jenis']
    if j in TETAP:
        return TETAP[j]
    if j == 'PenjelasanUnit':
        return slug(n['label']) if n.get('label') else f'unit-u{urut}'
    if j == 'PenjelasanPasal' and n.get('cakupan') and len(n['cakupan']) > 1:
        return f"pasal-{slug(n['cakupan'][0])}-{slug(n['cakupan'][-1])}"
    awal = AWALAN.get(j, slug(j))
    return f"{awal}-{slug(n['nomor'])}" if n.get('nomor') else f'{awal}-u{urut}'


def pasang_iri(doc):
    base = NS_DATA + doc['slug']
    doc['iri'] = base
    dipakai, simpul_iri, induk = set(), {}, {}
    doc['catatan'] = []

    def unik(iri):
        if iri not in dipakai:
            dipakai.add(iri)
            return iri
        k = 2
        while f'{iri}-{k}' in dipakai:
            k += 1
        doc['catatan'].append(f'IRI ganda diberi akhiran: {iri}-{k}')
        dipakai.add(f'{iri}-{k}')
        return f'{iri}-{k}'

    def jalan(n, iri_induk, n_induk, urut):
        seg = segmen(n, urut)
        if n['jenis'] in DATAR and not n['dikutip'] and n_induk is not None and n_induk['jenis'] in ('BatangTubuh', 'Buku', 'Bab', 'BagianKhusus', 'Bagian', 'Paragraf'):
            iri = unik(f'{base}/{seg}')
        else:
            iri = unik(f'{iri_induk}/{seg}')
        n['iri'], n['urutan'] = iri, urut
        simpul_iri[iri] = n
        induk[iri] = n_induk
        for i, a in enumerate(n['anak'], 1):
            jalan(a, iri, n, i)

    for z in ('pembukaan', 'batang', 'penutup', 'penjelasan', 'lampiran'):
        n = doc.get(z)
        if not n:
            continue
        n['iri'] = unik(f"{base}/{ZONA[n['jenis']]}")
        n['urutan'] = len([x for x in ('pembukaan', 'batang', 'penutup', 'penjelasan', 'lampiran')[:('pembukaan', 'batang', 'penutup', 'penjelasan', 'lampiran').index(z) + 1] if doc.get(x)])
        simpul_iri[n['iri']] = n
        induk[n['iri']] = None
        for i, a in enumerate(n['anak'], 1):
            jalan(a, n['iri'], n, i)
    doc['simpul'], doc['induk'] = simpul_iri, induk
    doc['pasal'], doc['pasal_kutip'] = {}, {}
    for iri, n in simpul_iri.items():
        if n['jenis'] == 'Pasal' and n.get('nomor'):
            if n['dikutip']:
                doc['pasal_kutip'][n['nomor']] = n
            elif n['nomor'] not in doc['pasal']:
                doc['pasal'][n['nomor']] = n
            else:
                doc['catatan'].append(f"Pasal {n['nomor']} muncul lebih dari sekali di batang tubuh")


def leluhur(doc, n):
    out, p = [], doc['induk'].get(n['iri'])
    while p is not None:
        out.append(p)
        p = doc['induk'].get(p['iri'])
    return out


def anak_bernomor(n, jenis, nomor, dalam=True):
    """Anak (lalu keturunan, bila `dalam`) berjenis `jenis` dengan nomor `nomor`."""
    for a in n['anak']:
        if a['jenis'] in jenis and (a.get('nomor') or '').lower() == str(nomor).lower():
            return a
    if dalam:
        for a in n['anak']:
            if a['jenis'] in ('Rincian', 'Ayat') and a['jenis'] not in ('KutipanPerubahan',):
                h = anak_bernomor(a, jenis, nomor, dalam=False)
                if h:
                    return h
    return None


def turun(n, ayat, huruf, angka):
    """Dari simpul Pasal turun ke ayat/huruf/angka; None bila satu tingkat tidak ditemukan."""
    if ayat:
        n = anak_bernomor(n, ('Ayat',), ayat, dalam=False)
        if n is None:
            return None
    for x in (huruf, angka):
        if x:
            n = anak_bernomor(n, PEMBAWA_RINCIAN, x)
            if n is None:
                return None
    return n


# ------------------------------------------------------------------ korpus
class Korpus:
    def __init__(self, docs):
        self.docs = docs
        self.per_slug = {d['slug']: d for d in docs}

    def peraturan_slug(self, r):
        return slug_peraturan(r['kode'], r['nomor'], r['tahun'], r.get('daerah'))


# ------------------------------------------------------------------ pembangun graf per dokumen
class Pembangun:
    def __init__(self, doc, korpus):
        self.doc, self.k = doc, korpus
        self.g = Graph()
        self.g.bind('odh', ODH)
        self.g.bind('data', Namespace(NS_DATA))
        self.D = URIRef(doc['iri'])
        self.daerah_asal = (doc['identitas']['kode'], doc['identitas']['daerah']) if doc['identitas']['kode'].startswith('perda') else None
        self.log_rujukan, self.log_relasi = [], []
        self.luar = {}            # iri peraturan luar korpus -> rujukan
        self._rel_tercatat = set()

    # ---- bantu
    def lit(self, s):
        return Literal(s, lang='id')

    def t(self, s, p, o):
        self.g.add((URIRef(s) if isinstance(s, str) else s, p, URIRef(o) if isinstance(o, str) and o.startswith('http') else o))

    def iri_peraturan(self, r):
        s = self.k.peraturan_slug(r)
        iri = NS_DATA + s
        if s not in self.k.per_slug and iri not in self.luar:
            self.luar[iri] = r
            self.t(iri, RDF.type, ODH[r['kelas'] if r['kelas'] in KODE_KE_KELAS.values() else 'PeraturanLainnya'])
            if r.get('nomor'):
                self.t(iri, ODH.nomor, Literal(str(r['nomor']), datatype=XSD.string))
            self.t(iri, ODH.tahun, Literal(int(r['tahun']), datatype=XSD.integer))
            nama = NAMA_JENIS.get(r['kode'], 'Peraturan')
            if r['kode'] == 'uud':
                nama = 'Undang-Undang Dasar Negara Republik Indonesia Tahun 1945'
            else:
                nama = f"{nama}{' ' + r['daerah'].title() if r.get('daerah') else ''} Nomor {r['nomor']} Tahun {r['tahun']}"
            self.t(iri, RDFS.label, self.lit(nama))
            self.t(iri, ODH.diLuarKorpus, Literal(True))
        return iri

    def bukan_diri(self, r):
        return self.k.peraturan_slug(r) != self.doc['slug']

    # ---- unit
    def unit(self, n, iri_induk):
        u = n['iri']
        self.t(u, RDF.type, ODH[n['jenis']])
        self.t(u, ODH.bagianDari, iri_induk)
        self.t(u, ODH.termasukPeraturan, self.D)
        self.t(u, ODH.urutan, Literal(int(n['urutan']), datatype=XSD.integer))
        if n.get('nomor'):
            self.t(u, ODH.nomor, Literal(str(n['nomor']), datatype=XSD.string))
        if n.get('label'):
            self.t(u, RDFS.label, self.lit(n['label']))
        if n.get('judul'):
            self.t(u, ODH.judulUnit, self.lit(n['judul']))
        if n['teks']:
            self.t(u, ODH.teks, self.lit('\n'.join(n['teks'])))
        if n['teks_penutup']:
            self.t(u, ODH.teksPenutup, self.lit('\n'.join(n['teks_penutup'])))
        if n['dikutip']:
            self.t(u, ODH.dikutip, Literal(True))
        if n.get('halaman'):
            self.t(u, ODH.halamanSumber, Literal(int(n['halaman']), datatype=XSD.integer))
        for a in n['anak']:
            self.unit(a, u)

    def identitas(self):
        d, i = self.doc, self.doc['identitas']
        self.t(self.D, RDF.type, ODH[i['kelas']])
        self.t(self.D, ODH.judul, self.lit(d['judul']))
        if i.get('tentang'):
            self.t(self.D, ODH.tentang, self.lit(i['tentang']))
        if i.get('nomor'):
            self.t(self.D, ODH.nomor, Literal(str(i['nomor']), datatype=XSD.string))
        if i.get('tahun'):
            self.t(self.D, ODH.tahun, Literal(int(i['tahun']), datatype=XSD.integer))
        self.t(self.D, ODH.idSumber, Literal(d['id'], datatype=XSD.string))
        self.t(self.D, RDFS.label, self.lit(f"{NAMA_JENIS.get(i['kode'], 'Peraturan')}{' ' + i['daerah'].title() if i.get('daerah') else ''} Nomor {i['nomor']} Tahun {i['tahun']}"))
        for reg in d['register']:
            self.t(self.D, ODH.nomorRegister, Literal(reg, datatype=XSD.string))
        for z in ('pembukaan', 'batang', 'penutup', 'penjelasan', 'lampiran'):
            n = d.get(z)
            if n:
                self.unit(n, self.D)

    # ---- peristiwa dan penempatan
    def penutup(self):
        d = self.doc
        hitung = Counter()
        self.tgl = {}
        for p in d['peristiwa']:
            kelas = 'PeristiwaPengundangan' if p['jenis'].lower().startswith('diundangkan') else 'PeristiwaPenetapan'
            nama = 'pengundangan' if kelas == 'PeristiwaPengundangan' else 'penetapan'
            hitung[nama] += 1
            e = f"{d['iri']}/peristiwa/{nama}" + (f'-{hitung[nama]}' if hitung[nama] > 1 else '')
            self.t(self.D, ODH.memilikiPeristiwa, e)
            self.t(e, RDF.type, ODH[kelas])
            self.t(e, RDFS.label, self.lit(p['jenis']))
            if p.get('tanggal'):
                self.t(e, ODH.tanggal, Literal(p['tanggal'], datatype=XSD.date))
                self.tgl.setdefault(nama, p['tanggal'])
            if p.get('tempat'):
                self.t(e, ODH.tempat, Literal(p['tempat'], datatype=XSD.string))
            if p.get('jabatan'):
                self.t(e, ODH.jabatanPejabat, Literal(p['jabatan'], datatype=XSD.string))
            if p.get('nama'):
                self.t(e, ODH.namaPejabat, Literal(p['nama'], datatype=XSD.string))
            self.t(e, ODH.teks, self.lit('\n'.join(p['baris'])))
            if d.get('penutup'):
                self.t(e, ODH.bersumberDari, d['penutup']['iri'])
        hp = Counter()
        for pn in d['penempatan']:
            hp[pn['slug']] += 1
            e = f"{d['iri']}/penempatan/{pn['slug']}" + (f"-{hp[pn['slug']]}" if hp[pn['slug']] > 1 else '')
            self.t(self.D, ODH.ditempatkanDalam, e)
            self.t(e, RDF.type, ODH[pn['kelas']])
            self.t(e, RDFS.label, self.lit(pn['teks']))
            if pn.get('tahun'):
                self.t(e, ODH.tahunPenempatan, Literal(int(pn['tahun']), datatype=XSD.integer))
            if pn.get('nomor'):
                self.t(e, ODH.nomorPenempatan, Literal(str(pn['nomor']), datatype=XSD.string))

    # ---- rujukan
    def teks_unit(self, n):
        return ' '.join(n['teks'] + n['teks_penutup'])

    def jangkar_pasal(self, n):
        """Pasal tempat unit berada; untuk unit penjelasan: Pasal batang tubuh yang dijelaskan."""
        for a in [n] + leluhur(self.doc, n):
            if a['jenis'] == 'Pasal':
                return a
            if a['jenis'] == 'PenjelasanPasal' and a.get('sasaran'):
                return a['sasaran'][0]
        return None

    def cari_relatif(self, n, ayat, huruf, angka):
        if ayat:
            p = self.jangkar_pasal(n)
            if p is None:
                return None
            return turun(p, ayat, huruf, angka)
        x = huruf or angka
        rantai = [n] + leluhur(self.doc, n)
        for a in rantai:
            if a['jenis'] in ('Pembukaan', 'BatangTubuh', 'Penjelasan', 'PenjelasanPasalDemiPasal'):
                break
            if a['jenis'] == 'PenjelasanPasal' and a.get('sasaran'):
                a = a['sasaran'][0]
            h = anak_bernomor(a, PEMBAWA_RINCIAN, x, dalam=False)
            if h is not None and h is not n:
                return h
            if a['jenis'] == 'Pasal':
                break
        return None

    def sasaran_unit(self, doc_t, p, a, h, k, pakai_kutip=False):
        pasal = (doc_t['pasal_kutip'].get(p) if pakai_kutip else None) or doc_t['pasal'].get(p)
        return turun(pasal, a, h, k) if pasal is not None else None

    def iri_luar(self, reg_iri, p, a, h, k):
        """Rantai simpul UnitRujukan untuk unit di peraturan luar korpus."""
        cur, induk = reg_iri, reg_iri
        for awal, v, lbl in (('pasal', p, 'Pasal'), ('ayat', a, 'ayat'), ('rincian', h or k, 'huruf' if h else 'angka')):
            if not v:
                continue
            cur = f'{cur}/{awal}-{slug(v)}'
            self.t(cur, RDF.type, ODH.UnitRujukan)
            self.t(cur, ODH.bagianDari, induk)
            self.t(cur, ODH.nomor, Literal(str(v), datatype=XSD.string))
            self.t(cur, RDFS.label, self.lit(f'{lbl} ({v})' if awal == 'ayat' else f'{lbl} {v}'))
            induk = cur
        return cur

    def rujukan(self, n, reg_ubah):
        teks = self.teks_unit(n)
        if not teks.strip() or n['jenis'] in ('JudulPenjelasan',):
            return
        u = n['iri']
        regs = rujukan_peraturan(teks, self.daerah_asal)
        for r in regs:
            if self.bukan_diri(r):
                self.t(u, ODH.merujukPeraturan, self.iri_peraturan(r))
        for h in rj.temukan(teks, regs):
            for (p, a, hf, ak) in h['sasaran']:
                tujuan, status, ket = None, 'tak_terselesaikan', ''
                if h['relatif']:
                    t = self.cari_relatif(n, a, hf, ak)
                    tujuan, status = (t['iri'], 'dalam') if t is not None else (None, 'tak_terselesaikan')
                    ket = 'relatif ' + h['relatif']
                elif h['peraturan'] not in (None, 'ini') and self.bukan_diri(h['peraturan']):
                    r = h['peraturan']
                    s = self.k.peraturan_slug(r)
                    if s in self.k.per_slug:
                        t = self.sasaran_unit(self.k.per_slug[s], p, a, hf, ak)
                        tujuan, status = (t['iri'], 'antar') if t is not None else (None, 'tak_terselesaikan')
                        ket = f'dalam korpus: {s}'
                    else:
                        tujuan, status = self.iri_luar(self.iri_peraturan(r), p, a, hf, ak), 'luar'
                        ket = f'luar korpus: {s}'
                else:
                    # urutan: Pasal peraturan ini -> Pasal peraturan yang diubah (dalam korpus) -> Pasal kutipan (bunyi baru/
                    # pasal sisipan) di peraturan ini -> simpul rujukan peraturan yang diubah di luar korpus
                    hanya_diri = h['peraturan'] is not None          # "... ini" atau menyebut nomor peraturan ini sendiri
                    calon = ['diri'] if hanya_diri else (['ubah', 'kutip', 'diri', 'luar'] if n['dikutip'] else ['diri', 'ubah', 'kutip', 'luar'])
                    s_ubah = self.k.peraturan_slug(reg_ubah) if reg_ubah is not None else None
                    for c in calon:
                        t, ket_c = None, ''
                        if c == 'diri':
                            t, ket_c = self.sasaran_unit(self.doc, p, a, hf, ak), 'peraturan ini'
                        elif c == 'kutip' and reg_ubah is not None:
                            pk = self.doc['pasal_kutip'].get(p)
                            t, ket_c = (turun(pk, a, hf, ak) if pk is not None else None), 'bunyi baru dalam kutipan perubahan'
                        elif c == 'ubah' and s_ubah in self.k.per_slug:
                            t, ket_c = self.sasaran_unit(self.k.per_slug[s_ubah], p, a, hf, ak), f'peraturan yang diubah: {s_ubah}'
                        elif c == 'luar' and reg_ubah is not None and s_ubah not in self.k.per_slug:
                            tujuan, status, ket = self.iri_luar(self.iri_peraturan(reg_ubah), p, a, hf, ak), 'luar', f'peraturan yang diubah (luar korpus): {s_ubah}'
                            break
                        if t is not None:
                            tujuan, ket = t['iri'], ket_c
                            status = 'antar' if c == 'ubah' else 'dalam'
                            break
                    if tujuan is None:
                        ket = 'tidak ditemukan: ' + ', '.join(calon)
                if tujuan is not None and tujuan != u:
                    self.t(u, ODH.merujuk, tujuan)
                elif tujuan is None:
                    self.t(u, ODH.teksRujukan, Literal(h['teks'], datatype=XSD.string))
                self.log_rujukan.append({'dokumen': self.doc['id'], 'unit': u, 'teks_rujukan': h['teks'],
                                         'sasaran': '/'.join(x or '-' for x in (p, a, hf, ak)), 'status': status,
                                         'tujuan': tujuan or '', 'keterangan': ket})

    # ---- relasi antarperaturan
    def relasi(self, nama, reg, unit_iri, bukti):
        if reg is None or not self.bukan_diri(reg):
            return
        o = self.iri_peraturan(reg)
        self.t(self.D, ODH[nama], o)
        if unit_iri and nama in ('mencabut', 'mengubah'):
            self.t(self.D, ODH.ketentuanPencabutan if nama == 'mencabut' else ODH.ketentuanPerubahan, unit_iri)
        kunci = (nama, o, unit_iri or '')
        if kunci not in self._rel_tercatat:
            self._rel_tercatat.add(kunci)
            self.log_relasi.append({'dokumen': self.doc['id'], 'relasi': nama, 'peraturan': o, 'unit': unit_iri or '', 'bukti': rapat(bukti)[:300]})

    def teks_pernyataan(self, n):
        """Teks unit + rincian di bawahnya (bukan ayat, bukan kutipan), urut seperti tercetak."""
        bag = list(n['teks'])
        for a in n['anak']:
            if a['jenis'] == 'Rincian':
                bag.append(self.teks_pernyataan(a))
        return ' '.join(bag + n['teks_penutup'])

    def semua(self, akar, jenis):
        out = []

        def jl(n):
            if n['jenis'] in jenis:
                out.append(n)
            for a in n['anak']:
                jl(a)
        if akar:
            jl(akar)
        return out

    def bangun(self):
        d = self.doc
        self.identitas()
        self.penutup()
        # peraturan yang diubah: dari judul peraturan perubahan, lalu dari Pasal yang menyatakan perubahan
        reg_ubah_doc = None
        mj = re.search(r'\bPERUBAHAN\b', d['judul'], re.I)
        if mj:
            regs = [r for r in rujukan_peraturan(d['judul'][mj.end():], self.daerah_asal) if self.bukan_diri(r)]
            if regs:
                reg_ubah_doc = regs[0]
                self.relasi('mengubah', reg_ubah_doc, None, d['judul'])
        mc = re.search(r'\bPENCABUTAN\b', d['judul'], re.I)
        if mc:
            for r in rujukan_peraturan(d['judul'][mc.end():], self.daerah_asal):
                self.relasi('mencabut', r, None, d['judul'])
        pasal_ubah = {}
        rx_ubah = re.compile(r'(?<!telah\s)(?<!dapat\s)(?<!akan\s)\b(?:diubah|disisipkan|ditambah(?:kan)?|dihapus)\b(?=[^.]*?(?:sebagai\s+berikut|sehingga|berbunyi|:))', re.I)
        for p in self.semua(d['batang'], ('Pasal', 'Ayat')):
            if p['dikutip']:
                continue
            tk = ' '.join(p['teks'])
            ubah = bool(rx_ubah.search(tk))
            if not ubah and RX_PERUBAHAN_LAMA.search(tk) and rujukan_peraturan(tk, self.daerah_asal):
                ubah = ragam.pakai('L10')                          # aturan L10: "dihapuskan dan diganti"
            if ubah:
                regs = [r for r in rujukan_peraturan(tk, self.daerah_asal) if self.bukan_diri(r)]
                if regs:
                    pasal_ubah[p['iri']] = regs[0]
                    self.relasi('mengubah', regs[0], p['iri'], tk)
                elif reg_ubah_doc is not None:
                    self.relasi('mengubah', reg_ubah_doc, p['iri'], tk)
        # dasar hukum
        for b in self.semua(d['pembukaan'], ('ButirDasarHukum',)):
            for r in rujukan_peraturan(self.teks_pernyataan(b), self.daerah_asal):
                self.relasi('berdasarkan', r, None, self.teks_pernyataan(b))
        # pencabutan: kalimat performatif di batang tubuh (bukan kutipan) dan diktum "Mencabut"
        kandidat = [n for n in self.semua(d['batang'], ('Pasal', 'Ayat')) if not n['dikutip']] + self.semua(d['pembukaan'], ('Memutuskan',))
        for n in kandidat:
            tk = self.teks_pernyataan(n)
            regs = rujukan_peraturan(tk, self.daerah_asal)
            terikat = {(h['peraturan']['awal']) for h in rj.temukan(tk, regs) if isinstance(h['peraturan'], dict)}
            if RX_MENCABUT_AKTIF.match(tk) and ragam.pakai('L4'):     # aturan L4: pencabutan bentuk aktif
                batas = re.search(r'\bMenetapkan\b', tk)
                for r in regs:
                    if r['awal'] not in terikat and (batas is None or r['awal'] < batas.start()):
                        self.relasi('mencabut', r, n['iri'], tk)
                continue
            verba = [(m, False) for m in RX_PENCABUTAN.finditer(tk)] + [(m, True) for m in RX_PENCABUTAN_LAMA.finditer(tk)]
            for m, pola_lama in verba:
                awal_kal = max([x.end() for x in re.finditer(r'\.\s+(?=[A-Z])', tk[:m.start()])] or [0])
                awal_kal = max([awal_kal] + [x.end() for x in RX_TETAP_BERLAKU.finditer(tk[:m.start()])])
                potong = [awal_kal] + [awal_kal + x.end() for x in re.finditer(r';', tk[awal_kal:m.start()])] + [m.start()]
                segmen = [(potong[i], potong[i + 1]) for i in range(len(potong) - 2, -1, -1)]   # dari kata kerja mundur
                dipilih = []
                for a0, b0 in segmen:
                    if not re.search(r'[A-Za-z]{3,}', tk[a0:b0]):      # segmen kosong (mis. sesudah ';' rincian terakhir)
                        continue
                    di = [r for r in regs if a0 <= r['awal'] < b0 and r['awal'] not in terikat
                          and not RX_RIWAYAT_UBAH.search(tk[max(a0, r['awal'] - 150):r['awal']])]
                    if not di:
                        break
                    dipilih += di
                if dipilih and pola_lama and not ragam.pakai('L3'):   # aturan L3: "ditarik kembali", "dihapuskan dan diganti"
                    continue
                for r in dipilih:
                    self.relasi('mencabut', r, n['iri'], tk[awal_kal:m.end()])
        # mulai berlaku: rumusan terakhir di batang tubuh (bukan kutipan)
        mb = None
        for n in self.semua(d['batang'], ('Pasal', 'Ayat', 'Rincian')):
            if n['dikutip']:
                continue
            tk = ' '.join(n['teks'])
            temu = list(RX_MULAI_BERLAKU.finditer(tk))
            if not temu:
                lama = list(RX_MULAI_BERLAKU_LAMA.finditer(tk))
                temu = lama if lama and ragam.pakai('L6') else []
            for m in temu:
                mb = (n, rapat(m.group('cara')), rapat(m.group(0)))
        if mb:
            n, cara, kal = mb
            e = f"{d['iri']}/peristiwa/mulai-berlaku"
            self.t(self.D, ODH.memilikiPeristiwa, e)
            self.t(e, RDF.type, ODH.PeristiwaMulaiBerlaku)
            self.t(e, RDFS.label, self.lit('Mulai berlaku'))
            self.t(e, ODH.caraMulaiBerlaku, self.lit(cara))
            self.t(e, ODH.bersumberDari, n['iri'])
            tgl = None
            if (re.search(r'tanggal\s+diundangkan', cara, re.I) or (re.search(r'hari\s+diundangkan', cara, re.I) and ragam.pakai('L6'))) \
                    and not RX_SELANG.search(cara):
                tgl = self.tgl.get('pengundangan')
            elif re.search(r'tanggal\s+ditetapkan', cara, re.I):
                tgl = self.tgl.get('penetapan')
            elif RX_SELANG.search(cara) and self.tgl.get('pengundangan'):
                jml, sat = int(RX_SELANG.search(cara).group(1)), RX_SELANG.search(cara).group(2).lower()
                tgl = tambah_tanggal(self.tgl['pengundangan'], jml, sat)
            else:
                tgl = tanggal_dari(cara)
            if tgl:
                self.t(e, ODH.tanggal, Literal(tgl, datatype=XSD.date))
            self.log_relasi.append({'dokumen': d['id'], 'relasi': 'mulaiBerlaku', 'peraturan': tgl or '', 'unit': n['iri'], 'bukti': kal})
        # penjelasan -> unit yang dijelaskan
        self.penjelasan()
        # rujukan di semua unit bertek
        for iri, n in d['simpul'].items():
            if n['jenis'] in ('Pembukaan', 'BatangTubuh', 'Penutup', 'Penjelasan'):
                continue
            atas = [a for a in [n] + leluhur(d, n) if a['iri'] in pasal_ubah]
            reg_u = pasal_ubah[atas[0]['iri']] if atas else reg_ubah_doc
            self.rujukan(n, reg_u)
        return self.g

    def penjelasan(self):
        d = self.doc
        self.penj_tak = 0
        for n in self.semua(d.get('penjelasan'), ('PenjelasanPasal',)):
            sasaran = []
            for no in n.get('cakupan') or [n['nomor']]:
                t = (d['pasal_kutip'].get(no) if n['dikutip'] else None) or d['pasal'].get(no) or d['pasal_kutip'].get(no)
                if t is not None:
                    sasaran.append(t)
            n['sasaran'] = sasaran
            for t in sasaran:
                self.t(n['iri'], ODH.menjelaskan, t['iri'])
            if not sasaran:
                self.penj_tak += 1
                d['catatan'].append(f"penjelasan {n['label']} tidak menemukan Pasal di batang tubuh")
            ctx_ayat = None
            for u in n['anak']:
                if u['jenis'] != 'PenjelasanUnit' or not sasaran:
                    continue
                lbl = u.get('label') or ''
                tujuan = []
                if re.match(r'^\s*Ayat', lbl, re.I):
                    for a in re.findall(r'\d+[a-z]?', lbl):
                        t = anak_bernomor(sasaran[0], ('Ayat',), a, dalam=False)
                        if t is not None:
                            tujuan.append(t)
                    ctx_ayat = tujuan[0] if tujuan else None
                elif re.match(r'^\s*(?:Huruf|huruf|Hurufj?|Angka|angka|butir|Butir)', lbl):
                    x = re.sub(r'^\s*(?:Huruf|huruf|Angka|angka|butir|Butir)\s*', '', lbl).strip(' .:')
                    for wadah in ([ctx_ayat] if ctx_ayat is not None else []) + [sasaran[0]]:
                        t = anak_bernomor(wadah, PEMBAWA_RINCIAN, x)
                        if t is not None:
                            tujuan.append(t)
                            break
                for t in tujuan:
                    self.t(u['iri'], ODH.menjelaskan, t['iri'])


def tambah_tanggal(iso, jml, satuan):
    t = datetime.date.fromisoformat(iso)
    if satuan == 'hari':
        return (t + datetime.timedelta(days=jml)).isoformat()
    bulan = jml * (12 if satuan == 'tahun' else 1)
    y, m = divmod(t.month - 1 + bulan, 12)
    y += t.year
    import calendar
    return datetime.date(y, m + 1, min(t.day, calendar.monthrange(y, m + 1)[1])).isoformat()


# ------------------------------------------------------------------ statistik triple (mengikuti pembagian Tabel I Lex2KG)
P_STRUKTUR = {ODH.bagianDari, ODH.termasukPeraturan, ODH.urutan, ODH.judulUnit, ODH.halamanSumber, ODH.dikutip}


def kategori(s, p, o, luar, korpus_iri):
    s, o_s = str(s), str(o)
    if p == RDF.type:
        return 'penetapan kelas'
    if s in luar or any(s.startswith(x + '/') for x in luar):
        return 'rujukan ke luar korpus'
    if p in (ODH.teks, ODH.teksPenutup) and '/peristiwa/' not in s:
        return 'teks'
    if p == ODH.merujuk or p in (ODH.merujukPeraturan, ODH.berdasarkan):
        tgt_doc = NS_DATA + o_s[len(NS_DATA):].split('/')[0]
        src_doc = NS_DATA + s[len(NS_DATA):].split('/')[0]
        if tgt_doc not in korpus_iri:
            return 'rujukan ke luar korpus'
        return 'rujukan dalam peraturan' if tgt_doc == src_doc else 'rujukan antarperaturan'
    if p == ODH.teksRujukan:
        return 'rujukan tak terselesaikan'
    if p in (ODH.mencabut, ODH.mengubah, ODH.ketentuanPencabutan, ODH.ketentuanPerubahan):
        return 'perubahan dan pencabutan'
    if p == ODH.menjelaskan:
        return 'penjelasan'
    if '/peristiwa/' in s or '/penempatan/' in s or p in (ODH.memilikiPeristiwa, ODH.ditempatkanDalam):
        return 'peristiwa dan penempatan'
    if p in P_STRUKTUR or (p in (ODH.nomor, RDFS.label) and s not in korpus_iri):
        return 'struktur'
    return 'metadata'


# ------------------------------------------------------------------ utama
def simpan_json(doc, path):
    def bersih(n):
        if n is None:
            return None
        return {k: (v if k != 'anak' else [bersih(a) for a in v]) for k, v in n.items() if k not in ('sasaran',)}
    data = {k: (bersih(v) if k in ('pembukaan', 'batang', 'penutup', 'penjelasan', 'lampiran') else v)
            for k, v in doc.items() if k not in ('simpul', 'induk', 'pasal', 'pasal_kutip')}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')


def tulis_csv(path, baris, kolom):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=kolom)
        w.writeheader()
        w.writerows(baris)


def tanggal_dokumen(d):
    """Tanggal pengundangan, atau penetapan, atau 1 Januari tahun judul (untuk memilih era aturan)."""
    tg = {('pengundangan' if p['jenis'].lower().startswith('diundangkan') else 'penetapan'): p.get('tanggal') for p in d['peristiwa']}
    return tg.get('pengundangan') or tg.get('penetapan') or (f"{d['identitas']['tahun']}-01-01" if d['identitas'].get('tahun') else None)


def main(folder_run=None, mode='semua'):
    ragam.MODE = mode
    run = Path(folder_run) if folder_run else HASIL_EKSTRAKSI / cap_waktu()
    if run.exists() and any(run.iterdir()):
        raise SystemExit(f'folder run sudah berisi, tidak ditimpa: {run}')
    for sub in ('ttl', 'json', 'log'):
        (run / sub).mkdir(parents=True, exist_ok=True)
    log = open(run / 'log' / 'ekstraksi.log', 'w', encoding='utf-8')

    def catat(s):
        print(s)
        log.write(s + '\n')

    catat(f'mulai {datetime.datetime.now().isoformat(timespec="seconds")}  masukan={MASUKAN_MD}  mode_ragam_lama={mode}')
    # tanggal tiap dokumen untuk mode 'sebelum_uu12' (urai awal dengan semua aturan; hasil urai awal tidak dipakai)
    mode_asli, ragam.MODE = ragam.MODE, 'semua'
    tgl_dok = {}
    for f in sorted(MASUKAN_MD.glob('*.md')):
        ragam.mulai_dokumen(f.stem)
        d0 = urai_dokumen(f)
        tgl_dok[f.name] = tanggal_dokumen(d0)
    ragam.MODE = mode_asli
    ragam.hitungan.clear()
    docs = []
    for f in sorted(MASUKAN_MD.glob('*.md')):
        ragam.mulai_dokumen(f.stem, tgl_dok[f.name])
        d = urai_dokumen(f)
        d['tanggal_era'] = tgl_dok[f.name]
        d['ragam_lama_aktif'] = ragam.aktif()
        i = d['identitas']
        d['slug'] = slug_peraturan(i['kode'], i['nomor'], i['tahun'], i['daerah'])
        docs.append(d)
    for d in docs:
        pasang_iri(d)
        meta_no, meta_th = d['meta'].get('nomor'), d['meta'].get('tahun')
        if (str(d['identitas']['nomor']), str(d['identitas']['tahun'])) != (str(meta_no), str(meta_th)):
            d['catatan'].append(f"nomor/tahun di judul ({d['identitas']['nomor']}/{d['identitas']['tahun']}) berbeda dari front matter ({meta_no}/{meta_th}); identitas mengikuti judul tercetak")
    slug_ganda = [s for s, c in Counter(d['slug'] for d in docs).items() if c > 1]
    if slug_ganda:
        raise SystemExit(f'slug peraturan ganda: {slug_ganda}')
    korpus = Korpus(docs)
    korpus_iri = {d['iri'] for d in docs}

    gab = Graph()
    gab.bind('odh', ODH)
    gab.bind('data', Namespace(NS_DATA))
    baris_dok, baris_ruj, baris_rel, stat_total = [], [], [], Counter()
    stat_dok = []
    for d in docs:
        ragam.mulai_dokumen(d['meta'].get('id') or d['id'], d['tanggal_era'])
        b = Pembangun(d, korpus)
        g = b.bangun()
        g.serialize(run / 'ttl' / f"{d['slug']}.ttl", format='turtle', encoding='utf-8')
        simpan_json(d, run / 'json' / f"{d['id']}.json")
        gab += g
        luar = set(b.luar)
        st = Counter(kategori(s, p, o, luar, korpus_iri) for s, p, o in g)
        stat_total.update(st)
        stat_dok.append({'dokumen': d['id'], **st, 'total': len(g)})
        hit = Counter(n['jenis'] for n in d['simpul'].values() if not n['dikutip'])
        hit_kutip = Counter(n['jenis'] for n in d['simpul'].values() if n['dikutip'])
        ruj = Counter(r['status'] for r in b.log_rujukan)
        baris_dok.append({'dokumen': d['id'], 'iri': d['iri'], 'kelas': d['identitas']['kelas'], 'nomor': d['identitas']['nomor'],
                          'tahun': d['identitas']['tahun'], 'buku': hit['Buku'], 'bab': hit['Bab'], 'bagian': hit['Bagian'],
                          'paragraf': hit['Paragraf'], 'pasal': hit['Pasal'], 'ayat': hit['Ayat'], 'rincian': hit['Rincian'],
                          'kutipan_perubahan': hit['KutipanPerubahan'] + hit_kutip['KutipanPerubahan'],
                          'unit_dalam_kutipan': sum(hit_kutip.values()), 'butir_menimbang': hit['ButirKonsiderans'],
                          'butir_mengingat': hit['ButirDasarHukum'], 'penjelasan_pasal': hit['PenjelasanPasal'] + hit_kutip['PenjelasanPasal'],
                          'penjelasan_pasal_tak_terkait': b.penj_tak, 'peristiwa': len(d['peristiwa']), 'penempatan': len(d['penempatan']),
                          'rujukan_unit': len(b.log_rujukan), 'rujukan_dalam': ruj['dalam'], 'rujukan_antar': ruj['antar'],
                          'rujukan_luar': ruj['luar'], 'rujukan_tak_terselesaikan': ruj['tak_terselesaikan'],
                          'triple': len(g), 'catatan': ' | '.join(d['catatan'])})
        baris_ruj += b.log_rujukan
        baris_rel += b.log_relasi
        catat(f"{d['id']:<36} triple={len(g):>6} pasal={hit['Pasal']:>3} rujukan={len(b.log_rujukan):>4} "
              f"(dalam {ruj['dalam']}, antar {ruj['antar']}, luar {ruj['luar']}, tak {ruj['tak_terselesaikan']})")
    gab.serialize(run / 'gabungan.ttl', format='turtle', encoding='utf-8')
    gab.serialize(run / 'gabungan.nt', format='nt', encoding='utf-8')
    tulis_csv(run / 'log' / 'dokumen.csv', baris_dok, list(baris_dok[0]))
    tulis_csv(run / 'log' / 'rujukan.csv', baris_ruj, ['dokumen', 'unit', 'teks_rujukan', 'sasaran', 'status', 'tujuan', 'keterangan'])
    tulis_csv(run / 'log' / 'relasi.csv', baris_rel, ['dokumen', 'relasi', 'peraturan', 'unit', 'bukti'])
    era = {d['id']: ('sebelum UU 12/2011' if (d['tanggal_era'] or '9999') < ragam.TANGGAL_UU12 else 'sesudah UU 12/2011') for d in docs}
    baris_ragam = []
    for kode, (uraian, alasan) in ragam.ATURAN.items():
        pakai = {dk: n for (k, dk), n in ragam.hitungan.items() if k == kode}
        baris_ragam.append({'kode': kode, 'uraian': uraian, 'alasan': alasan, 'jumlah_pemakaian': sum(pakai.values()),
                            'dokumen': len(pakai),
                            'dokumen_sebelum_uu12': sum(1 for dk in pakai if era.get(dk) == 'sebelum UU 12/2011'),
                            'dokumen_sesudah_uu12': sum(1 for dk in pakai if era.get(dk) == 'sesudah UU 12/2011'),
                            'daftar_dokumen': ' '.join(sorted(pakai))})
    tulis_csv(run / 'log' / 'aturan_ragam_lama.csv', baris_ragam, list(baris_ragam[0]))
    tulis_csv(run / 'log' / 'era_dokumen.csv', [{'dokumen': d['id'], 'tanggal': d['tanggal_era'], 'era': era[d['id']],
                                                 'ragam_lama_aktif': d['ragam_lama_aktif']} for d in docs],
              ['dokumen', 'tanggal', 'era', 'ragam_lama_aktif'])
    kat = ['metadata', 'struktur', 'teks', 'rujukan dalam peraturan', 'rujukan antarperaturan', 'rujukan ke luar korpus',
           'rujukan tak terselesaikan', 'perubahan dan pencabutan', 'penjelasan', 'peristiwa dan penempatan', 'penetapan kelas']
    tulis_csv(run / 'log' / 'statistik_triple_per_dokumen.csv', [{k: r.get(k, 0) for k in ['dokumen'] + kat + ['total']} for r in stat_dok], ['dokumen'] + kat + ['total'])
    ringkasan = {'run': run.name, 'dokumen': len(docs), 'triple_gabungan': len(gab), 'triple_jumlah_per_dokumen': sum(r['triple'] for r in baris_dok),
                 'statistik_kategori_per_dokumen_dijumlah': {k: stat_total.get(k, 0) for k in kat},
                 'rujukan_status': dict(Counter(r['status'] for r in baris_ruj)), 'relasi': dict(Counter(r['relasi'] for r in baris_rel)),
                 'peraturan_luar_korpus': len({s for s in gab.subjects(ODH.diLuarKorpus, Literal(True))})}
    (run / 'log' / 'ringkasan.json').write_text(json.dumps(ringkasan, ensure_ascii=False, indent=1), encoding='utf-8')
    catat(json.dumps(ringkasan, ensure_ascii=False, indent=1))
    catat(f'selesai {datetime.datetime.now().isoformat(timespec="seconds")}  keluaran={run}')
    log.close()
    return run


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != '-' else None, sys.argv[2] if len(sys.argv) > 2 else 'semua')
